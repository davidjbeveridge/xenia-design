---
name: xenia-critic-loop
description: Runs a bounded visual-quality feedback loop using screenshots or rendered frames in a fresh context, separated from implementation code and prior rationale. Use when a design needs objective aesthetic critique, comparison against references, agency-level polish, or a scored repair plan. Deterministic diagnostics should run first; use this skill only for judgment that scripts cannot provide. It can be invoked directly for critique without editing.
license: MIT
compatibility: Needs rendered images and preferably a fresh-context subagent with vision. Python 3.9+ builds critic packets. Has a single-context fallback when subagents are unavailable.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Visual Critic Loop

Judge the rendered result, not the effort, code, or implementer's explanation.

## Before invoking a critic

1. Run deterministic capture and diagnostics first. For web work, use `xenia-web-proof`.
2. Supply the validated design brief.
3. Supply the current screenshot(s) at relevant states and viewports.
4. For a showcase `signature_experience`, supply the first proof and baseline/candidate under matched viewport, time, scroll and input state. Supply playback or interaction evidence for timing, depth, continuity and response; still sequences cannot prove timing or audio. Include actual listening evidence when sound matters; explicitly mark unavailable inspection unresolved.
5. Optionally supply 2-4 professional references as a quality baseline or moodboard, not a copying target.
6. Do not supply source code, implementation history, prior critiques, token cost, or sunk effort.

Build a consistent packet:

```bash
python scripts/build_critic_packet.py \
  --brief design-brief.json \
  --screenshot renders/desktop.png \
  --screenshot renders/mobile.png \
  --reference references/reference-1.png \
  --iteration 1 \
  --out critic/iteration-01.md
```

Attach the named images when invoking the critic. Add repeatable `--media <path>` entries for playback/interaction evidence; listing a file does not inspect it. Use supported playback/listening tools and report any unavailable modality.

## Fresh-context rule

Preferred: invoke a strong vision-capable critic in a fresh context with only the packet and images.

Fallback when no fresh-context tool exists:

- Save the packet.
- Deliberately ignore implementation details and prior rationale.
- Evaluate from the images first.
- State that context isolation was unavailable.
- Run one critique pass, not a pretend multi-agent conversation in the same context.

## Critic output

Require strict JSON matching the schema described in [references/critic-protocol.md](references/critic-protocol.md). The critic must:

- Score every rubric dimension.
- Give an overall score from 0-10.
- Name at most three highest-leverage gaps.
- Cite visible evidence by viewport/state and region.
- Identify what must be preserved.
- Score conceptual ambition and sensory realization separately. A simple concept can satisfy showcase ambition through exceptional craft; conceptual novelty cannot compensate for weak execution. Judge against the actual contract, not a preference for complexity.
- Report protected qualities individually as preserved, regressed or unverified, with evidence. A higher average never compensates for losing a selected strength.
- Penalize generic, excessive, decorative, incoherent, inaccessible, or obviously generated patterns.
- Avoid implementation prescriptions unless they are necessary to explain the visual fix.

## Repair loop

1. Implement only the top one to three gaps.
2. Re-render the same states and dimensions.
3. Invoke a fresh critic with the same rubric and no earlier critique.
4. Compare scores outside the critic context.

Default stop threshold: 9.0/10 and no high-severity gap.

Default maximum: two repair cycles; three for explicitly showcase-level work.

Stop early when:

- Improvement is less than 0.25 points.
- The critic repeats the same advice.
- A recommendation conflicts with product truth, accessibility, platform convention, or the design brief.
- The remaining issue is a conscious tradeoff.

Do not tell the critic the target score. The orchestrator owns stopping criteria.

## Reference-calibrated mode

When references exist, ask the critic to rank all images by polish and taste, then score the product separately against the brief. References establish a quality bar; they do not authorize copying layout, art, or identity.
