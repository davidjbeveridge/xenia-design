# Workflow record contract

The canonical task file remains `visual-design-run.json`. Its additive `workflow` object uses schema version 1. Legacy runbooks without this object remain readable; new runs include it. Mode, delivery stage, medium, scope, ambition, and identity freedom are independent.

Run the director's runbook `init` with `--mode studio|autopilot`, `--medium web|component|native|print|document|slides|diagram|image|video|audio|brand` (repeatable), and `--delivery-stage concept|prototype|production`. Existing flags and the nine-entry legacy technique ledger remain supported; additional stage evidence lives here instead of silently invalidating historical records.

The discovery helper accepts:

```sh
python scripts/discovery_tool.py validate visual-design-run.json --final --project .
python scripts/discovery_tool.py advance visual-design-run.json design
python scripts/discovery_tool.py feedback visual-design-run.json --text 'Keep the warmth, replace the illustrations' --kind asset --target hero --source user
```

`advance` rejects Studio implementation without a confirmed/delegated selection. Feedback is additive, records exact text separately from interpretation, and invalidates affected evidence. It never edits brand files, approves a direction, or promotes a local preference automatically.

Keep `knowledge`, `research`, `metaphors`, `decisions`, and `candidates` as bounded evidence records. `selection` records id, status (`open`, `proposed`, `confirmed`, `delegated`), source, and protected qualities. `assets` record id, medium, purpose, meaning, origin, status (`ready`, `placeholder`, `omitted`), required flag, rights (`cleared`, `unknown`, `not-applicable`), and evidence or replacement brief.

`checks` map names to status (`passed`, `skipped`, `failed`, `unverified`), rationale, and evidence IDs. Final substantial work requires brief, rendered, visual, copy, subtraction, ai-tells, outcomes, delight, continuity, accessibility, rights, and medium checks. Interactive media also require functional and performance checks. Skips need a scope-specific reason. Rendered and visual checks cannot be skipped. Passing requires an inspected evidence reference, not only prose.

`evidence` records id, project-relative path, SHA-256, inspection (`inspected` or `uninspected`), kind (`render`, `playback`, `listening`, `test`, `source`, `review`), and relevant capture state. `artifact_sources` record the final source paths and hashes; recheck these after edits. Hashes establish identity, not creative quality. Each inspected evidence item binds `source_hashes` to the full current artifact-source map. The production compiler revalidates files under `--project` or, when omitted, the runbook directory. Missing inspection never becomes a verified quality claim.

The quality record includes overall score, dimension scores, preserved/regressed/unverified qualities, severe gaps, critic evidence, requested/actual model and effort, isolation, and cycle history. Unknown telemetry remains null. Target scores must be finite numbers. Concepts can be complete presentations awaiting selection, with labeled placeholders and production briefs; that never implies production readiness. Production requires selected direction, finished required assets, cleared rights, source-bound evidence, and no unresolved serious defects.

A critique-only task can finish with a low artifact score and documented defects because its deliverable is the review. A Studio concept presentation can reach Deliver before selection, but implementation of an unselected direction and production handoff remain blocked. Every selected protected quality needs a named review; an empty review list is not preservation. A video, 3D animation, or audio asset inside a web artifact still requires appropriate playback/listening evidence.
