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
- Review composition and structure before micro-details.
- Be specific and opinionated.
- Do not reward complexity.
- Do not assume animation or generated imagery is automatically better.
- Flag clichéd AI patterns only when they are visible and unearned.
- Treat native platform controls and plain typography as strengths when they fit.
- Do not infer unseen interactions from a still image.
