"""
CoralHost
=========

A prototype for services that host an optional, expensive "enhancement"
dependency (a symbiont) which provides most of the service's value but
becomes a liability under sustained stress.

Biological source material
---------------------------
Coral bleaching (Buddemeier & Fautin's "Adaptive Bleaching Hypothesis",
1993): a coral hosts zooxanthellae algae, which photosynthesize and
supply ~90% of the coral's energy. Under sustained thermal stress,
photosynthesis produces reactive oxygen byproducts that become toxic to
the coral. Past a threshold, the coral does NOT simply degrade -- it
actively EXPELS its symbionts, trading away most of its energy income
to stop the toxicity, and survives in a starved but stable "bleached"
state on stored reserves alone.

If conditions recover, the coral can be recolonized -- but field data
shows it's often by a DIFFERENT symbiont clade than before: e.g. clade D
Symbiodinium, which is more thermally tolerant but photosynthesizes
less efficiently than clade C. The coral comes back permanently more
conservative, not restored to its original performance.

Why this is a different computational primitive than what already
exists
----------------------------------------------------------------------
- A circuit breaker trips OFF and later resets back to the SAME
  configuration once the failure clears. There's no concept of coming
  back changed.
- A feature flag / kill switch is externally toggled by an operator or
  a rule; it doesn't decide FOR ITSELF to trade capability for survival
  partway through an incident, nor does it change its own future
  risk tolerance as a result of having done so once.
- CoralHost does both: (1) it self-triggers an expulsion under
  sustained (not momentary) stress, and (2) recovery is a genuine
  choice among alternatives with different cost/benefit profiles, and
  the system remembers the event and biases that choice conservatively
  afterward -- a permanent behavioral scar, not just a reset.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
import time


class HostState(Enum):
    SYMBIOTIC = "symbiotic"     # healthy, hosting a symbiont, full capability
    BLEACHED = "bleached"       # symbiont expelled, surviving on baseline reserves only
    RECOVERING = "recovering"   # stress has subsided, evaluating recolonization


@dataclass
class Symbiont:
    """
    An optional, costly capability the host can carry -- e.g. a
    personalization engine, an ML re-ranking layer, a rich-media
    enrichment step. Something that meaningfully boosts output quality
    but costs resources and gets more dangerous to keep running the
    longer stress persists.
    """
    clade: str                  # identifier for this particular implementation/variant
    energy_yield: float         # capability boost this symbiont provides (0.0-1.0)
    thermal_tolerance: float    # how much sustained stress it can take before turning toxic (0.0-1.0)
    metabolic_cost: float       # baseline resource overhead of hosting it at all


@dataclass
class CoralHost:
    """
    The host service itself. `baseline_capacity` is what it can do with
    zero symbionts -- degraded-but-alive, the coral's own tissue
    metabolism. Everything above that comes from whatever symbiont (if
    any) is currently hosted.
    """
    host_id: str
    baseline_capacity: float                 # capability with no symbiont at all
    bleaching_threshold: float = 0.7          # sustained stress level that triggers expulsion
    recovery_threshold: float = 0.2           # stress must stay below this to be eligible for recolonization
    sustained_window: float = 5.0             # seconds stress must persist to count as "sustained", not a blip

    state: HostState = HostState.SYMBIOTIC
    current_symbiont: Symbiont | None = None
    stress_level: float = 0.0
    _stress_breach_started_at: float | None = field(default=None, repr=False)
    _calm_started_at: float | None = field(default=None, repr=False)
    bleaching_events: int = 0                 # scar tissue: how many times this host has bleached

    # ------------------------------------------------------------------
    def acquire_symbiont(self, symbiont: Symbiont) -> None:
        """Initial colonization -- host takes on an enhancement capability."""
        self.current_symbiont = symbiont
        self.state = HostState.SYMBIOTIC

    # ------------------------------------------------------------------
    def experience_thermal_stress(self, intensity: float, now: float | None = None) -> None:
        """
        Report a stress reading (e.g. p99 latency, queue depth, error
        rate, cost-per-request -- whatever "heat" means for this host),
        normalized 0.0-1.0. Stress must be SUSTAINED past
        `sustained_window`, not momentary, to trigger bleaching --
        mirrors real reef data where brief heat spikes don't bleach
        coral, but weeks of elevated temperature does.
        """
        now = now if now is not None else time.time()
        self.stress_level = intensity

        if self.state != HostState.SYMBIOTIC or self.current_symbiont is None:
            return

        # a symbiont's own thermal_tolerance raises the effective threshold
        # before ITS byproducts turn toxic -- a more tolerant clade buys
        # the host more runway under the same external stress
        effective_threshold = self.bleaching_threshold + (
            self.current_symbiont.thermal_tolerance * 0.2
        )

        if intensity >= effective_threshold:
            if self._stress_breach_started_at is None:
                self._stress_breach_started_at = now
            elif now - self._stress_breach_started_at >= self.sustained_window:
                self._expel_symbiont()
        else:
            self._stress_breach_started_at = None  # stress dipped, breach timer resets

    # ------------------------------------------------------------------
    def _expel_symbiont(self) -> None:
        """
        Bleaching event: deliberately shed the expensive capability to
        stop it from becoming a liability. This is a controlled trade,
        not a crash -- the host drops to `baseline_capacity` and keeps
        serving.
        """
        self.current_symbiont = None
        self.state = HostState.BLEACHED
        self.bleaching_events += 1
        self._stress_breach_started_at = None
        self._calm_started_at = None

    # ------------------------------------------------------------------
    def observe_recovery(self, now: float | None = None) -> None:
        """
        Call periodically while bleached. Once stress has stayed below
        `recovery_threshold` for `sustained_window`, the host becomes
        eligible for recolonization -- but doesn't act until
        `attempt_recolonization` is called with an actual candidate pool.
        """
        now = now if now is not None else time.time()
        if self.state != HostState.BLEACHED:
            return

        if self.stress_level <= self.recovery_threshold:
            if self._calm_started_at is None:
                self._calm_started_at = now
            elif now - self._calm_started_at >= self.sustained_window:
                self.state = HostState.RECOVERING
        else:
            self._calm_started_at = None

    # ------------------------------------------------------------------
    def attempt_recolonization(self, candidate_pool: list[Symbiont]) -> Symbiont | None:
        """
        Choose a new symbiont from the available pool. This is the
        core novel behavior: the host does NOT simply seek the
        highest-`energy_yield` candidate (i.e. doesn't just restore
        itself to peak performance). Having bled before, it weighs
        `thermal_tolerance` more heavily each time it has bleached --
        a permanent, scar-tissue-driven shift toward conservatism,
        even though nothing forces it to pick that way.
        """
        if self.state != HostState.RECOVERING or not candidate_pool:
            return None

        # scar tissue: each prior bleaching event increases how much
        # thermal_tolerance is weighted relative to raw energy_yield
        tolerance_weight = min(0.85, 0.35 + 0.15 * self.bleaching_events)
        yield_weight = 1 - tolerance_weight

        def score(s: Symbiont) -> float:
            return (s.thermal_tolerance * tolerance_weight) + (s.energy_yield * yield_weight)

        chosen = max(candidate_pool, key=score)
        self.current_symbiont = chosen
        self.state = HostState.SYMBIOTIC
        self._calm_started_at = None
        return chosen

    # ------------------------------------------------------------------
    def effective_capacity(self) -> float:
        """What the host can actually deliver right now."""
        if self.current_symbiont is None:
            return self.baseline_capacity
        net = self.current_symbiont.energy_yield - self.current_symbiont.metabolic_cost
        return self.baseline_capacity + max(net, 0.0)


# ----------------------------------------------------------------------
# Demonstration
# ----------------------------------------------------------------------
if __name__ == "__main__":
    host = CoralHost("recommendation-host", baseline_capacity=0.25, sustained_window=0.0)

    clade_c = Symbiont(clade="clade-C-high-yield", energy_yield=0.7, thermal_tolerance=0.2, metabolic_cost=0.2)
    clade_d = Symbiont(clade="clade-D-heat-tolerant", energy_yield=0.4, thermal_tolerance=0.8, metabolic_cost=0.15)

    host.acquire_symbiont(clade_c)
    print(f"initial state: {host.state.value}, capacity={host.effective_capacity():.2f}, symbiont={host.current_symbiont.clade}")

    print("\n-- sustained load spike (a real incident, not a blip) --")
    host.experience_thermal_stress(0.9)
    time.sleep(0.01)
    host.experience_thermal_stress(0.9)  # second reading past sustained_window=0 triggers bleaching
    print(f"state: {host.state.value}, capacity={host.effective_capacity():.2f}, symbiont={host.current_symbiont}")

    print("\n-- stress subsides, host becomes eligible to recolonize --")
    host.stress_level = 0.05
    host.observe_recovery()  # starts the calm timer
    host.observe_recovery()  # calm has now persisted >= sustained_window
    print(f"state: {host.state.value}")

    chosen = host.attempt_recolonization([clade_c, clade_d])
    print(f"recolonized with: {chosen.clade} (host chose tolerance over raw yield, having bled once)")
    print(f"state: {host.state.value}, capacity={host.effective_capacity():.2f}")
