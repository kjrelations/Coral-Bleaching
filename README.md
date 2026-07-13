# Coral Bleaching

A prototype for services that host an optional, expensive "enhancement" dependency (a symbiont) which provides most of the service's value but becomes a liability under sustained stress.

A conversation with Claude Sonnet 5 on medium thinking yielded the following.
Censored Prompt due to the potential sensitive nature of the work:

> When working at my first job I came up with the idea to analogize a process in nature directly in code. I used the analogy of [REDACTED] to describe the process of [REDACTED] by naming variables with respect to the research. Make a speculative example that is directly analogous to this and produce novel code that analogizes a process in nature. I want variable names and functions to reflect the names of the processes. Come up with new prototype utilities from research into new systems that accomplish novel tasks. That is propose something novel that can be modelled computationally by analogy with an understood function in nature.

> Use a different analogy and explain what the prototype does

Response:

Good shift — let's use **coral bleaching**, because it produces a genuinely different-shaped system than the mesh did. The mesh was about *cooperation between healthy peers*. This one is about *a single system under sustained stress choosing to deliberately shed an expensive capability to survive*, then later re-acquiring a capability that trades performance for resilience.

**The biology, briefly:**

- A coral (the host) doesn't photosynthesize on its own. It hosts *zooxanthellae* (algal symbionts) inside its tissue, which photosynthesize and hand the coral most of its energy. In return the coral gives the algae shelter and CO₂.
- Under sustained heat/light stress, the symbiont's photosynthesis starts producing toxic byproducts. Past a threshold, the coral doesn't just "fail" — it **actively expels its symbionts** ("bleaching"). This isn't damage, it's a deliberate trade: the coral gives up most of its energy income to stop the toxic byproduct problem, and survives in a starved, colorless, but stable state.
- If stress subsides in time, the coral can be **recolonized** — but real reef biology shows it often recruits a *different clade* of algae than before, one with lower photosynthetic yield but higher thermal tolerance (the "Adaptive Bleaching Hypothesis," Buddemeier & Fautin 1993). The coral survives future stress better, permanently, at the cost of baseline performance.

That's the part with no clean existing pattern in software: **a system that responds to sustained stress by permanently downgrading itself to a more conservative configuration, on purpose, even after the stress passes.**

...

**What the prototype does, step by step:**

1. `CoralHost` starts `SYMBIOTIC`, hosting `clade_c` — a high-yield symbiont (0.7 capability boost) but thermally fragile (0.2 tolerance). Effective capacity: 0.25 baseline + 0.5 net from the symbiont = **0.75**.
2. A sustained stress reading of 0.9 comes in — well past the bleaching threshold. Because it *persists* (not a single blip), `experience_thermal_stress` calls `_expel_symbiont()`. The host doesn't crash or error — it deliberately drops its symbiont and falls to `BLEACHED` state, serving at its **baseline capacity of 0.25** on its own. That's the "controlled trade" — it gave up 2/3 of its capability on purpose to stop the stress from compounding.
3. `observe_recovery` watches for stress to stay *low* for a sustained window (mirrors real reefs: you need calm water for weeks, not a single good hour, before recolonization is viable). Once satisfied, state moves to `RECOVERING`.
4. `attempt_recolonization` is where the actual novel behavior lives: given a choice between `clade_c` (yield 0.7, tolerance 0.2 — the original) and `clade_d` (yield 0.4, tolerance 0.8), it **doesn't pick the one that restores peak performance**. It weights `thermal_tolerance` proportional to `bleaching_events` — having bleached once, it now values not-bleaching-again more than raw output. It picks `clade_d`, and the host comes back at capacity **0.50**, permanently below its original 0.75, in exchange for a much higher stress ceiling next time.

The mechanism that doesn't exist in standard fault-tolerance patterns: the system's *risk tolerance changes as a persistent side effect of having failed once* — not via an external policy update, but as an emergent property of the recovery function itself. A circuit breaker resets to identical behavior; this one comes back scarred and more conservative every time, asymptotically approaching a fully tolerance-weighted (low-yield, high-tolerance) configuration the more times it bleaches.
