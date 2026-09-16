# Xenia efficiency and quality audit

Objective: analyze both requested sessions operation by operation, generalize user
corrections, measure observed model/token use, design a credible smaller-model
route to excellent results, and implement automatic session reflection with a
replaceable GitHub issue transport. Preserve existing concurrent work.

| Milestone | Outcome / owner | Acceptance and evidence | Budget / stop |
|---|---|---|---|
| 1 | Reproducible session audit / root; read-only utility inventory / bounded worker | Snapshot both raw rollouts; count and classify every recorded tool operation; reconcile usage records without counting cumulative totals twice; record model metadata and coverage gaps. Local private ledgers plus aggregate report. | 35 active minutes; change extraction approach after 12 cycles without new evidence. |
| 2 | Generalized findings and executable roadmap / root | Every user correction maps to a general system opportunity; every operation family maps to deterministic, lightweight, or judgment route; ranked experiments have quality/cost acceptance criteria. | 25 active minutes; no claim of local-model equivalence without experiments. |
| 3 | Session reflection and GitHub reporting / worker + root integration | Schema, sanitized allowlisted payload, configurable transport, durable outbox, retry/dedup tests; director closeout instructions; real authorized issue creation/retrieval in xenia-design. | 30 active minutes; stop external publishing only on actual auth/transport blocker. |
| 4 | Integration / root | Targeted tests, suite validation, complete unit suite, checksum verification, diff checks; original-request audit and final report. | 15 active minutes; preserve unrelated active changes; do not commit, deploy, or publish client artifacts. |

Dependencies: session records and runtime metadata; current Xenia files; GitHub
authentication for real feedback submission. Existing site and naming work belongs
to another active task. No site edits, automatic redesign, local-model download, or
invented token prices are in scope. Raw session content stays outside the repo.

Continuation: all four milestones complete. Fixed snapshots cover 71 sessions,
3,315 calls, and 3,981 runtime
operations. All discovered child files available; no duplicate response/operation
IDs. Report is ANALYSIS.md; private ledgers and interactive index live under
Documents/Codex/2026-09-12/xenia-efficiency-private. Actual models and usage are
reported with cache/coverage limitations. Spark routing failed; bounded inventory
used worker. Root corrected feedback implementation after behavioral review and
expanded tests. 92 tests pass; suite validates with zero warnings; diff check
passes. GitHub issue 1 created and retrieved; repeat finalize produced no duplicate.
Installed director closeout instructions/tools updated with prior files backed up.
No site edits, commits, merges, deployment, or local-model benchmark in this task.

Budget checkpoint: extraction switched from oversized task-summary output and
hanging heredocs to fixed local snapshots and deterministic indexed ledgers. The
feedback packet changed from completion-summary acceptance to explicit failure
and concurrency tests. Full checksum verification and generated explorer script
syntax check passed. Full tool roadmap remains future work, not implied implementation.
