---
name: xenia-brief-forge
description: Converts product facts, constraints, an existing design system, and a selected creative direction into a concise executable visual-design contract. Use before implementing a new visual direction, broad redesign, or high-stakes interface; also use to constrain work inside an established system. The bundled validator catches missing requirements and vague aesthetic language. Do not use as a generic product-requirements document.
license: MIT
compatibility: Requires Python 3.9+ for validation and Markdown rendering; no third-party packages.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Design Brief Forge

Turn taste into decisions the implementer and critic can verify.

For broad showcase/frontier work, finalize this contract after representative experience-lab studies, not before discovery. Link the whole-encounter score and asset/craft plan in `experience_composition`: agency, attention/continuity, time authority, rest, sound, interruption and adaptations. Keep identity invariants separate from experimental freedoms. Record protected qualities and the selected archive; do not mistake a feasibility spike for art-quality evidence. Routine briefs may leave these optional fields empty.

## Build the contract

Start from `assets/design-brief.template.json`. Fill it with evidence from the user, repository, current product, selected direction, and platform.

The brief must distinguish:

- **Facts:** product behavior, audience, content, requirements, and supplied brand rules.
- **Decisions:** chosen composition, type, color, imagery, motion, density, and signature moves.
- **Constraints:** accessibility, platform conventions, performance, implementation, and existing components.
- **Anti-patterns:** concrete patterns this design must avoid.
- **Signature experience:** for showcase or frontier work, the encounter that makes the artifact extraordinary, what must survive simplification, and its first art-quality proof.
- **Acceptance evidence:** renders, states, viewports, interactions, and objective checks.

Do not use adjectives such as “premium,” “modern,” “clean,” “bold,” or “beautiful” without translating them into observable choices.

## Validate

```bash
python scripts/brief_tool.py validate design-brief.json --format json --out brief-validation.json
python scripts/brief_tool.py render design-brief.json --out design-brief.md
```

Fix every error. Warnings may remain only with explicit rationale.

## Creative discipline

- Choose one core idea.
- Limit signature moves to three. One is often enough.
- When `signature_experience.ambition_level` is `showcase` or `frontier`, describe its experience promise, defining moment, integration with content and controls, non-negotiable qualities, allowable simplifications, and first proof. Do not let the renderer replace it with a generic hero or decorative effect.
- Specify what remains conventional so novelty does not infect every control.
- Record exact content that must not be invented or changed.
- Record existing components that must be reused.
- Record where generated imagery or motion may appear and where it is prohibited.
- Include reduced-motion behavior and responsive priorities.
- Include copy voice and character constraints.

## Existing-system mode

When extending a mature product, `creative_direction.mode` must be `system-extension`. Populate `existing_system` with observed tokens and components. Novel moves must be local, reversible, and compatible with the system.

## Output

The validated JSON is the source of truth. The rendered Markdown is for human review. Pass the JSON—not a loose conversational summary—to the implementer and critic.

Read [references/brief-guide.md](references/brief-guide.md) for field-level guidance.

## Discovery and delivery-stage handoff

Consume the discovery/research question-and-evidence map, selected naming and metaphor decisions where relevant, actual visual studies, user feedback, and protected qualities before finalizing the executable brief. Message strategy happens before layout; copy polish remains a final pass. Reference `visual-design-run.json.workflow` for mode, stage, approval, asset status, and evidence rather than maintaining a second decision authority.

Do not finalize Studio implementation from a proposed selection. Concepts can be presented with labeled media placeholders and replacement briefs, but they cannot claim production readiness. Record which facts, system rules, and chosen strengths are fixed versus which parameters remain open to refinement. The production compiler's workflow validation checks those handoffs alongside this brief's existing validation.
