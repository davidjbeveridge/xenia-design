# Gate criteria and issue codes

## Core issue codes

| Code | Default level | Meaning |
|---|---|---|
| `brief.missing` | fail | Brief validation evidence was required but absent. |
| `brief.errors` | fail | The brief has one or more validation errors. |
| `functional.missing` | fail | Functional evidence was required but absent. |
| `functional.failure` | fail | A required functional check failed. |
| `web.inspect-missing` | fail | Web inspection evidence was required but absent. |
| `web.horizontal-overflow` | fail | Document width exceeds viewport tolerance. |
| `web.overflow-elements` | fail | Visible elements extend outside the viewport. |
| `web.clipped-text` | fail | Runtime inspection found likely clipped text. |
| `web.missing-alt` | fail | Rendered images have no `alt` attribute. Empty `alt=""` is allowed for decorative images. |
| `web.unnamed-interactive` | fail | Interactive control lacks a detectable accessible name. |
| `web.low-contrast` | fail | Approximate contrast fell below the configured threshold. Verify false positives over imagery/gradients before waiving. |
| `critic.missing` | fail | A critic result was required but absent. |
| `critic.invalid` | fail | Critic JSON lacks a usable score. |
| `critic.score` | fail | Score is below the requested threshold. |
| `critic.severe-gap` | fail | Unresolved critical/high visual gap. |
| `ai-tells.cluster` | warn | A configured pattern cluster needs design judgment. |
| `copy.findings` | warn | Copy lint has unresolved review signals. |
| `copy.duplicates` | warn | Runtime copy has duplicate groups that may be redundant. |

Project-specific checks may add codes under `functional.*`, `visual.*`, `performance.*`, or `project.*`.

## Functional JSON

Minimal accepted format:

```json
{
  "checks": [
    {"id": "primary-create-flow", "status": "pass", "evidence": "video or test id"},
    {"id": "mobile-navigation", "status": "fail", "details": "menu cannot be closed with Escape"}
  ]
}
```

Statuses `pass`, `passed`, `ok`, and `success` pass. Any other status fails.

## Waiver JSON

```json
{
  "waivers": [
    {
      "code": "web.low-contrast",
      "scope": "desktop: decorative footer watermark",
      "rationale": "Non-informational decoration; verified hidden from assistive technology.",
      "owner": "design lead",
      "disposition": "accepted"
    }
  ]
}
```

A waiver matches an issue code. Use a more specific `scope` when several instances share a code. The compiler records the waiver but cannot prove its validity. A missing owner, rationale, or accepted disposition does not waive the issue.

## Critic JSON

Expected fields:

- `overall_score`: number from 0 to 10.
- `top_gaps`: array with `severity`, `location`, `gap`, and repair intent.

Critical and high gaps block by default even when the numeric score passes.

## Strict mode

`--strict` promotes every unresolved warning to a blocker. Use for showcase surfaces, high-risk launches, or teams that have already tuned false positives. Do not turn strict mode on merely to create the appearance of rigor.
