---
name: xenia-direction-explorer
description: Generate broad seeded concept pools and select materially distinct visual directions before implementation. Explore premise, content arrangement, metaphor, media, and behavior rather than cosmetic variations.
license: MIT
metadata:
  suite: xenia-design
  version: "3.1.0"
---

# Xenia Direction Explorer

Go broad before deep. Read the actual brief, identity invariants, audience questions, intended outcome, content, platform, constraints, and explicit dislikes. Fixed facts are never randomized. Constrained extensions and focused fixes keep their shorter route unless divergence was invited.

Use `xenia-creative-seeds` for real entropy. The local `scripts/direction_matrix.py` accepts existing --count/--seed/--lock/--exclude/--format options and adds --pool-size and --min-distance. Record the emitted seed, axis-bank hash, sampled inputs, and rejected/selected candidates. A seed replays sampling, not the model's complete creative output.

Generate a broad concise inventory before prose treatments. For substantial exploration, 24-60 useful candidate ideas is a starting budget; stop when new candidates repeat rather than expand the space. Expand premise, content opening/sequence, arrangement, visitor role, metaphor, media, continuity, scale, and behavior. Styling supports those choices. Use `xenia-visual-metaphor` and `xenia-ambition-amplifier` to interpret promising stimuli.

The sampler selects for distance on meaningful axes, rejects contradictory constraints, and reports unsatisfiable diversity rather than silently weakening it. This is a coverage aid, not semantic or aesthetic proof. Manually reject concepts with the same underlying arrangement despite different labels.

Develop a manageable shortlist, honoring the requested count. Each treatment needs a core idea, real content hierarchy, composition, material/type/image strategy, encounter/behavior, meaningful tension, risks, and a defining visual proof. Do not fill pages with adjectives or make every candidate a full production build.

Use `xenia-experience-lab` to show the differences. Compare product/audience fit, distinctiveness, clarity, emotional force, extensibility, feasibility, conceptual ambition and sensory craft. No weighted average excuses a serious flaw. In Studio preserve alternatives and obtain selection/delegation; in Autopilot select within authority. Never merge incompatible ideas into a collage.

During refinement, lock selected strengths and mutate only open axes. Preserve exact favored variants; incorporate a trait only when it belongs to the coherent selected direction. Hand the selected studies and decisions to the ambition amplifier when needed, then brief forge. Keep random stimuli out of public copy and labels.

Example:

```sh
python scripts/direction_matrix.py --count 4 --pool-size 48 --min-distance 3 --seed launch-1 --format json
```
