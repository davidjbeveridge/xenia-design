---
name: xenia-discovery
description: Audit the business, audience, positioning, brand, content, and production brief; interview adaptively without making the user the designer. Use for vague briefs, brand creation, or consequential unknowns, not mandatory questionnaires.
license: MIT
metadata:
  suite: xenia-design
  version: "3.1.0"
---

# Xenia Discovery

Understand before committing. Read existing project instructions, the canonical identity, audience material, product behavior, approved claims, assets, and earlier decisions first. The design director owns the lifecycle and Studio/Autopilot mode; this specialist supplies the brief and decision evidence.

## Adaptive discovery

Use [the brand audit](references/brand-audit.md) as an internal coverage map, not a form. Classify each item as confirmed, sourced, hypothesis, delegated, or open. Preserve sources and contradictions. A founder interview is not validated customer research. Do not invent demographic precision, capabilities, customers, guarantees, legal claims, or testimonials.

Ask at most a few consequential questions per exchange. Prefer questions whose answers change the audience, message, evidence, layout, or outcome. Explain the consequence in plain language. Do not ask for known information, fonts, or layouts before understanding the job. Offer choices, a recommendation, or visible examples when the user does not know. Accept 'make it up', 'show alternatives', and 'you decide' as scoped creative delegation, not factual or spending authority.

For focused fixes and existing-system components, inspect only the local job, states, constraints, and surrounding context. Do not reopen naming or positioning unless the user requests it. For new brands, cover the complete audit progressively, deferring non-consequential unknowns. Research public questions through `xenia-design-research` before asking the owner to do that work.

## Communication and brand brief

Establish the primary audience and buyer separately; intended change or action; buying/usage trigger; current alternatives; supported differentiation; objections; proof; message order; personality and voice; existing identity and permitted changes; naming needs; production constraints. Select conventional names for controls and potentially distinctive names for brands through `xenia-naming`.

Map: audience question -> supported answer -> proof or asset -> next action. Develop this early; `xenia-copy-polish` still owns final visible-copy editing. Discover installed writing skills and canonical VOICE.md or equivalent instructions. Do not replace them with a second competing voice system.

## Records and tools

Reuse `.visual-design/project.json` for durable approved decisions. Keep task-specific exploration and feedback inside `visual-design-run.json.workflow`; reference canonical documents rather than duplicating tokens. Unselected ideas never become approved identity.

The portable helper `scripts/discovery_tool.py` initializes and validates the workflow extension, records scoped feedback, and prevents invalid stage advancement. It does not interview, research, render, dispatch agents, or certify taste. The director runbook integrates it automatically; standalone commands are documented in [the record contract](references/records.md).

Return the known brief, important uncertainties, question-and-evidence map, and the next decision. In Studio, stop at the agreed decision surface. In Autopilot, proceed on reversible, recorded assumptions unless a non-delegated consequential conflict remains.
