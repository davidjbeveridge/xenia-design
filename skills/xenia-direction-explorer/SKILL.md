---
name: xenia-direction-explorer
description: Generates multiple materially different visual directions before implementation. Use for greenfield products, broad redesigns, concept exploration, art direction, or when a design feels generic and needs a stronger point of view. It combines external entropy with a deterministic direction matrix, then turns the strongest candidates into developed creative directions. Do not use for routine extensions inside a mature design system unless the user explicitly invites divergence.
license: MIT
compatibility: Requires Python 3.9+ for the bundled matrix generator. Uses xenia-creative-seeds when installed as a sibling skill.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Design Direction Explorer

Go broad before deep. Produce different design ideas, not cosmetic variants of one idea.

## Inputs

Collect or infer:

- Product or artifact purpose.
- Primary audience and job.
- Surface and platform.
- Required content, states, and interactions.
- Existing brand/design constraints.
- Emotional target.
- Feasibility and accessibility constraints.
- Explicit dislikes and clichés to avoid.

For an established product, extract identity invariants first. A broad experiential request allows invention within them; do not equate strict identity with low ambition. Constrained routine extensions return to the existing system without broad exploration.

## Deterministic exploration

1. Generate an external seed with the sibling `xenia-creative-seeds` script, or supply a stable seed from the task:

   ```bash
   python ../xenia-creative-seeds/scripts/seedkit.py string --length 64 --format json
   ```

2. Generate a budgeted set of stimuli, then usually develop 4–6 treatments for showcase/frontier work or 2–3 hypotheses otherwise. The matrix count is not a requirement to develop every sample:

   ```bash
   python scripts/direction_matrix.py --count 6 --seed '<seed>' --format json > directions.json
   ```

3. Use `--lock axis=value` for hard art-direction constraints and `--exclude axis=value` for known dislikes.

The matrix is a stimulus, not a finished design. Do not expose random words or arbitrary axis labels in the final interface. For a showcase concept, pair its output with broad ordinary inputs and behavior/mechanism inputs from `xenia-ambition-amplifier`; their contribution must affect the concept, not merely decorate its explanation.

## Expand each skeleton

For each candidate, write enough to establish a viable experience. A short premise is useful for comparison; a developed treatment may need 400–900 words or more. Do not pad a complete idea, and do not cut a strong idea into an elevator pitch. Cover:

1. **Core idea:** the one sentence a designer would remember.
2. **Composition:** how the surface is organized; avoid default hero-left/art-right and repeated card grids unless justified.
3. **Material and type:** texture, shape language, typography character, color strategy, and image language.
4. **Encounter and behavior:** what the visitor sees or does, what changes or becomes apparent, and what remains continuous.
5. **Tension:** the deliberately unusual pairing that keeps the result off the median.
6. **Risk:** what could make it tacky, confusing, inaccessible, expensive, or merely a conventional page with an effect added.

Reject candidates that differ only by palette, font, border radius, or illustration style.

## Score and select

Score 1-10 on:

- Product fit.
- Differentiation.
- Usability and hierarchy.
- Feasibility.
- Emotional fit.
- Extensibility into a coherent system.
- Conceptual ambition: whether the artifact changes the visitor’s experience rather than merely its styling.
- Sensory-production ambition: whether its material, light, scale, and behavior could become exceptional with craft.

Default weighted selection: product fit 25%, differentiation 15%, usability 15%, feasibility 10%, emotional fit 10%, extensibility 5%, conceptual ambition 10%, sensory-production ambition 10%. Do not select an ordinary option merely because its implementation is familiar; distinguish known blockers from untested assumptions.

Select one direction in autopilot mode. Preserve strong alternatives as separate branches, especially user-favored experiments; incorporation into the winner is not a condition of retention. Do not combine incompatible ideas into a collage.

## Output

Return or save:

- The seed.
- Candidate skeletons.
- Expanded directions.
- Score table.
- Selected direction.
- Three specific anti-patterns to avoid.
- The rationale for selection.

For showcase or frontier work, hand the selected directions—not just one winner—to `xenia-ambition-amplifier` before convergence. Otherwise hand the selected direction to `xenia-brief-forge`.

Read [references/direction-axes.md](references/direction-axes.md) when adjusting the matrix or diagnosing repetitive outputs.
