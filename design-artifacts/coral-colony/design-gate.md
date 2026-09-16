# Production design gate

**Status:** FAIL
**Critic score:** 8.8
**Functional checks:** 5/5 passed

## Summary

- Active blockers: 5
- Active warnings: 2
- Waived issues: 0

## Active issues

- **FAIL · `critic.score`:** Critic score 8.80 is below threshold 9.00. _(design-artifacts/coral-colony/final-critic.json)_
- **FAIL · `experience-review.status`:** Experience review did not pass (unresolved). _(design-artifacts/coral-colony/experience-review.json)_
- **FAIL · `experience-review.mismatched`:** Baseline and candidate archives do not share matching context. _(design-artifacts/coral-colony/experience-review.json)_
- **FAIL · `experience-review.protected-quality`:** Protected quality is unverified. _(design-artifacts/coral-colony/experience-review.json)_
- **FAIL · `experience-review.listening_evidence`:** Experience review requires listening_evidence as a nonempty list of strings. _(design-artifacts/coral-colony/experience-review.json)_
- **WARN · `copy.findings`:** Copy lint has 8 unresolved review signals. _(design-artifacts/coral-colony/copy-lint.json)_
- **WARN · `copy.duplicates`:** Copy inventory has 1 duplicate groups to review. _(design-artifacts/coral-colony/copy-lint.json)_

## Waived issues

- None.

## Required human check

Inspect the latest renders directly against the design brief or established system. The deterministic result does not prove visual quality, complete accessibility, or pixel-perfect fidelity.
