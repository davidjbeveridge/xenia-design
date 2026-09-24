---
name: xenia-experience-lab
description: Run bounded perceptual design experiments and preserve the strongest rendered variants with reproducible evidence. Use when a visual experience needs meaningful comparison, parameter exploration, or an immutable baseline/candidate archive; do not use for ordinary styling tweaks or to claim visual quality from metadata alone.
license: MIT
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Design Experience Lab

Treat the lab as an idea-first and material-first practice. Explore meaningful
changes in framing, scale, density, response speed, lighting, continuity, and
material—not six prose variants or cosmetic palette swaps. Work from actual
rendered outputs, then preserve the strongest exact version with its state.

Use `scripts/experiment_tool.py sample` to create bounded, reproducible
parameter packets. Numeric dimensions use `{"min": n, "max": n}` and
categorical dimensions use `{"choices": [...]}` (a bare list is also
accepted). The tool never executes a render command.

Examples:

```bash
python3 scripts/experiment_tool.py sample --seed 41 --count 8 \
  --space '{"scale":[0.8,1.2],"density":{"choices":["sparse","dense"]}}'
python3 scripts/experiment_tool.py archive --project . --archive ./.experience-archives \
  --name baseline-01 --manifest capture.json
python3 scripts/experiment_tool.py verify ./.experience-archives/baseline-01
python3 scripts/experiment_tool.py compare ./.experience-archives/baseline-01 \
  ./.experience-archives/candidate-01
```

Fill `assets/archive-manifest.template.json` into a project-local `capture.json` with actual file paths and observed state before archiving. Use
`assets/experience-score-craft-plan.template.json` to author the encounter before the brief and review it after rendering. Its composition score is a sequence like a musical score, not a numeric grade. A passing metadata check cannot turn placeholder template values into observed proof.

Use `archive` only with an explicit manifest listing project-relative `source`,
`assets`, and `evidence` files. The manifest must record render/source seeds,
parameters, camera, viewport, time, scroll, input trace, interaction state,
renderer/version metadata, and protected qualities. Archives are immutable,
reject traversal and symlinks, and copy only named files. Use `verify` after
copying or before review; hashes prove preservation, not visual quality.

Review baseline and candidate with matching viewport, time, and inputs before
claiming no regression. Score the experience across attention, continuity,
change, time authority, rest, sound, interruption, and adaptation. Record a
craft plan covering source, role, material, light, framing, and details.
Retain a silent functional fallback and reduced-motion/touch behavior.

This skill preserves artifacts and metadata only. It does not run application
code, renderers, uploads, publishing, or external providers.

## Studio concept studies and controlled refinement

The director chooses the working mode and next decision. Show enough actual visual/media evidence to judge the direction without building every candidate fully. Respect requested concept counts. Record feedback text separately from interpretations, retain unselected strong branches, and vary only unresolved parameters after selection. Archives must include source versions, bank hashes, render state, and actual files: seed replay alone does not reproduce model output. Concept placeholders must be labeled and include replacement briefs. Approval of a still does not approve a motion treatment that has not been played.
