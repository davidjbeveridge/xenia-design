---
name: design-direction-explorer
description: Generates multiple materially different visual directions before implementation. Use for greenfield products, broad redesigns, concept exploration, art direction, or when a design feels generic and needs a stronger point of view. It combines external entropy with a deterministic direction matrix, then turns the strongest candidates into concise creative directions. Do not use for routine extensions inside a mature design system unless the user explicitly invites divergence.
license: MIT
compatibility: Requires Python 3.9+ for the bundled matrix generator. Uses creative-seeds when installed as a sibling skill.
metadata:
  suite: visual-design-skills
  version: "1.0.0"
  role: design-technique
---

# Design Direction Explorer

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

If this is an established product extension, stop and route back to the existing design system unless divergence is explicitly allowed.

## Deterministic exploration

1. Generate an external seed with the sibling `creative-seeds` script, or supply a stable seed from the task:

   ```bash
   python ../creative-seeds/scripts/seedkit.py string --length 64 --format json
   ```

2. Generate 4-10 direction skeletons:

   ```bash
   python scripts/direction_matrix.py --count 6 --seed '<seed>' --format json > directions.json
   ```

3. Use `--lock axis=value` for hard art-direction constraints and `--exclude axis=value` for known dislikes.

The matrix is a stimulus, not a finished design. Do not expose random words or arbitrary axis labels in the final interface.

## Expand each skeleton

For each candidate, write no more than 120 words covering:

1. **Core idea:** the one sentence a designer would remember.
2. **Composition:** how the surface is organized; avoid default hero-left/art-right and repeated card grids unless justified.
3. **Material and type:** texture, shape language, typography character, color strategy, and image language.
4. **Interaction:** one or two signature behaviors, not an animation on everything.
5. **Tension:** the deliberately unusual pairing that keeps the result off the median.
6. **Risk:** what could make it tacky, confusing, inaccessible, or expensive.

Reject candidates that differ only by palette, font, border radius, or illustration style.

## Score and select

Score 1-10 on:

- Product fit.
- Differentiation.
- Usability and hierarchy.
- Feasibility.
- Emotional fit.
- Extensibility into a coherent system.

Default weighted selection: product fit 30%, differentiation 20%, usability 20%, feasibility 15%, emotional fit 10%, extensibility 5%.

Select one direction in autopilot mode. Keep the runner-up only when it contains a useful move that can be incorporated without producing a collage of ideas.

## Output

Return or save:

- The seed.
- Candidate skeletons.
- Expanded directions.
- Score table.
- Selected direction.
- Three specific anti-patterns to avoid.
- The rationale for selection.

Then hand the selected direction to `design-brief-forge`.

Read [references/direction-axes.md](references/direction-axes.md) when adjusting the matrix or diagnosing repetitive outputs.
