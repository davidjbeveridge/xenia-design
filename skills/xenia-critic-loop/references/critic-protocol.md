# Critic protocol

## Rubric

The bundled `assets/critic-rubric.json` totals 100 points. Convert the weighted result to a 0-10 overall score, but do not mechanically average away a high-severity defect.

## Required JSON shape

```json
{
  "iteration": 1,
  "overall_score": 7.8,
  "summary": "One sentence.",
  "dimensions": [
    {
      "id": "composition-hierarchy",
      "score": 7.5,
      "evidence": ["desktop: hero focal point competes with navigation"]
    }
  ],
  "top_gaps": [
    {
      "severity": "high",
      "location": "desktop hero",
      "gap": "Specific visible problem",
      "repair_intent": "What should become true",
      "preserve": "What must not be lost"
    }
  ],
  "preserve": ["Specific successful choice"],
  "reference_ranking": [],
  "confidence": 0.86
}
```

## Critic prompt principles

- Imagine how an excellent studio would execute the same intended direction.
- For a showcase signature experience, distinguish a missing defining moment from an imperfect implementation. “Beautifully executed, but still not ambitious enough” is a valid verdict.
- Review composition and structure before micro-details.
- Be specific and opinionated.
- Do not reward complexity.
- Do not assume animation or generated imagery is automatically better.
- Flag clichéd AI patterns only when they are visible and unearned.
- Treat native platform controls and plain typography as strengths when they fit.
- Do not infer unseen interactions from a still image. Request temporal evidence when the contract depends on transformation, spatial continuity, or behavior.
- Assess the entire encounter: attention handoffs, audience agency, hold/rest states, transition causality, interruption, adaptation and sound. Mark what was not actually played, heard or operated as unverified.
- Separate a technical prototype from representative art quality. Inspect focal size, crop, silhouette, foreground/depth, material detail and the relationship to type, not only whether an effect exists.
- Compare protected strengths under matched conditions. Record baseline/candidate archive paths, evidence, context match and any regressions in an experience-review report for the production gate. Missing evidence or a protected regression blocks an unqualified pass regardless of the score.

## 3.1 workflow integration

The director's resource budget and diagnosis-on-plateau policy replace fixed two/three-cycle stopping defaults. A plateau is not a passing result. Development partners and independent acceptance critics are different roles. Do not show the target score or prior numerical critiques to the independent critic. Report observed strengths and regressions individually. Preserve the existing JSON fields for compatibility; additional workflow quality/evidence records live in the runbook extension. Unknown actual model, effort, isolation, playback, or listening stays unknown, not inferred from a request.
