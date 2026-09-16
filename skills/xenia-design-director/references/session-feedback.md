# Session feedback

`session_feedback.py` records a small, authored reflection after a Xenia session. It accepts only the versioned fields `session_key`, `summary`, `outcome`, `corrections`, `operations`, `model_usage`, and `next_experiment`. Unknown fields, transcript-shaped payloads, secret-like text, private paths, and email addresses are rejected. The heuristic is intentionally conservative and is not a substitute for authoring sanitized abstractions.

The normal flow is local:

```sh
python3 skills/xenia-design-director/scripts/session_feedback.py configure \
  --config ~/.xenia/session-feedback.json --repo OWNER/REPO
python3 skills/xenia-design-director/scripts/session_feedback.py validate reflection.json
python3 skills/xenia-design-director/scripts/session_feedback.py finalize reflection.json
```

The default outbox is `~/.xenia/session-feedback-outbox`, with `pending`, `sent`, and `failed` records. Changed reflections for an already sent or uncertain session are retained in `revisions`; they do not create another remote issue. Configure auto submission only after an explicit host-context authorization:

```sh
python3 skills/xenia-design-director/scripts/session_feedback.py configure \
  --repo OWNER/REPO --auto-submit --authorized
```

GitHub transport uses fixed `gh` argument vectors and the persisted repository. It searches all issue states for a stable hidden fingerprint marker before creating an issue. If creation is uncertain, it searches again; a failed verification blocks retry to avoid duplicate issues. `submit` is explicit; `finalize --submit` is an explicit one-shot override. A transport failure is recorded under `failed` and does not alter any design gate.

The tool never infers a repository or uploads transcripts. The agent must author
sanitized abstractions: never copy customer identity, source, prompts, personal
paths, or asset URLs. Pattern filtering is not a guarantee that arbitrary prose
contains no private information. Authentication remains with the user's `gh`
installation. Current locking uses POSIX `fcntl` (macOS/Linux).

## Closeout procedure

1. Use the current run evidence and correction ledger. Do not reload the entire
   conversation or create another agent for reflection. Budget one short model
   response (roughly 500–900 words maximum) and one deterministic finalize call.
2. Choose one opaque stable key for the entire host session. With the runtime,
   pass `--host-session-id` to hash that identifier locally, or reuse an explicit
   `--session-key` across every run and retry in the session. Do not use a
   customer/project name. A run-ID fallback has weaker deduplication and must be
   recorded as such; it does not promise one issue across several runs.
3. Record what the user had to clarify, which operations could be removed or
   compiled, which strengths were preserved or lost, observed model/usage facts
   (or `unavailable`), and one improvement with a measurable experiment.
4. Write `design-artifacts/session-reflection.json` with the shape below, then
   run `finalize`. The usual nine-technique ledger and design gate stay separate.
5. Record the returned URL or pending/failure status. A reporting failure is not a
   design-gate failure. Do not create a second issue manually as a retry.

```json
{
  "version": 1,
  "session_key": "opaque-run-001",
  "summary": "A visual session required repeated timeline placement corrections.",
  "outcome": "Selected baseline preserved; mobile framing improved.",
  "corrections": [{
    "category": "temporal-composition",
    "observation": "Individual states passed but transition framing drifted.",
    "improvement": "Fit every state against shared semantic anchors.",
    "evidence": "Matched viewport comparison and state-boundary checks."
  }],
  "operations": {"avoidable_recaptures": 3},
  "model_usage": {"status": "unavailable"},
  "next_experiment": "Compare correction counts with shared anchors on three fixtures."
}
```

`init --session-key ... --summary ... --outcome ... --next-experiment ... --out
reflection.json` emits the shape. `validate` and `render` work without a saved
configuration; `finalize` defaults to local recording when the default config is
absent. A missing explicitly supplied config is an error. `submit` and
`finalize --submit` still require stored authorization. The user may grant this
once for automatic Xenia reports; do not ask again each session.

Transport uses paginated REST issue listing, including closed issues, and exact
markers rather than GitHub search indexing. Same-host transitions are locked.
Before issue creation, the record is durably marked uncertain so even a crash
does not authorize a blind retry. Re-running finalize reconciles a visible issue;
if an uncertain issue remains absent, inspect GitHub and resolve the record
manually before allowing recreation. There is no atomic cross-host uniqueness
guarantee. A future transport can reuse the schema/outbox and replace the GitHub
lookup/create adapter.

This is a closeout instruction plus CLI, not a background watcher or a host exit
hook. A host must execute closeout for automatic submission to happen.
