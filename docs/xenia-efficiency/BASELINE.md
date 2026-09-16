# M0 baseline evidence

2026-09-13 UTC. Existing working tree preserved; no commit or reset. The private archive contains 167 regular files with a SHA-256 member manifest and Git status/HEAD metadata. It excludes ignored dependencies, symlinks and private session snapshots. Dependencies must be reprovisioned rather than inferred from the archive. Baseline path is in CONTINUATION.md.

Before runtime integration:

- `python3 validate_suite.py`: 19 skills, zero errors/warnings.
- `python3 -m unittest discover -s tests -q`: 92 tests passed.
- Installed skill files compared by SHA-256 against checkout (excluding new runtime and caches): no differences.
- Previous audit workers are completed; previous Spark worker failed quota. New contracts and packets workers use configured worker role (Luna); actual response model metadata not exposed, so no measured model claim.

Evaluation definition: evaluation.json. This freezes task identities, seeds, route counts and thresholds. Executable task fixtures and quality anchor approval remain required before benchmark execution. No benchmark result has been produced.
