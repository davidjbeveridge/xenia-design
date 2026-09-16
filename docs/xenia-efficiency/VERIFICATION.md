# Verification

- `python3 validate_suite.py`: 19 skills, zero errors, zero warnings.
- `python3 -m unittest discover -s tests`: 92 passed, including 7 audit and 16
  feedback tests. This is suite/tool proof, not local-model or artistic parity.
- `git diff --check`: passed.
- `shasum -a 256 -c SHA256SUMS`: passed after refreshing only this task's entries.
- Generated private operation explorer: inline JavaScript syntax check passed.
- Runtime audit: 71 fixed snapshots; 3,315 model tool calls and 3,981 overlapping
  runtime operations. No duplicate response usage IDs or runtime operation IDs
  across snapshots. All discovered descendant files were present.
- Reporting: configured authorized automatic submission to
  `davidjbeveridge/xenia-design`; actual issue
  [1](https://github.com/davidjbeveridge/xenia-design/issues/1) created and retrieved.
  A second call through the installed CLI returned the saved receipt. Remote
  verification found exactly one matching session-feedback issue.
- Installed director: copied the new audit/feedback scripts and feedback reference;
  inserted closeout instructions and reflection evidence entry without replacing
  unrelated installed instructions. Prior files and SHA-256 receipt are in the
  private evidence directory's `installed-director-before` and
  `installed-feedback-receipt.json`.
- Reporting boundaries: closeout execution required; POSIX host lock, not distributed
  atomic uniqueness. Conservative text filtering is not a semantic privacy proof.
  Raw transcripts remain local and are not attached to the issue.
- No commit, merge, deployment, model installation, or site modification performed.

Rebuild the audit with explicit rollout paths and an optional read-only Codex
state database:

```sh
python3 skills/xenia-design-director/scripts/session_audit.py \
  /absolute/rollout-A.jsonl /absolute/rollout-B.jsonl \
  --state-db /absolute/state_5.sqlite --out /private/audit-output \
  --private-content
```

Use snapshot files for repeatable reanalysis; re-reading an active session changes
the audited cutoff. `--private-content` deliberately retains raw inputs locally;
omit it for metadata-only output. Neither mode makes network or model calls.
