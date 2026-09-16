# Motion decision table

| Need | Preferred technique |
|---|---|
| Clarify hover, selection, expansion, or navigation | CSS/native animation |
| Preserve spatial continuity between UI states | CSS/native, FLIP, or platform transition |
| Animate a vector diagram or line drawing | SVG or canvas |
| React continuously to pointer, data, or physics | Canvas/WebGL |
| Show complex glass, fluid, cloth, fracture, smoke, or cinematic transformation | Generated video may be justified |
| Interpolate between art-directed product keyframes | Generated video may be justified |
| Add “life” to a static page with no communication purpose | Skip motion |

## Hard constraints

- Respect `prefers-reduced-motion` or the platform equivalent.
- Never require motion to understand or operate the product.
- Avoid continuous ambient animation near reading or data-entry tasks.
- Do not autoplay audio.
- Generated media must have a poster and failure fallback.
- Resolve generated video through `xenia-media-router`. The explicit current request wins, followed by project and user preferences. Verify availability, capability, rights, and billing/auth separately.
