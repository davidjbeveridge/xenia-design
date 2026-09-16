---
name: xenia-motion-enrichment
description: Chooses the simplest appropriate motion technique—no motion, CSS/native animation, canvas/WebGL, or generated video—and integrates it with performance and reduced-motion safeguards. Use for animated focal graphics, material or physical effects, keyframe interpolation, scroll-scrub transitions, or interfaces whose state change needs stronger spatial continuity. Generated video is exceptional, not the default.
license: MIT
compatibility: Generated motion may use any user-selected built-in skill, MCP capability, CLI, local renderer, or hosted video service. Deterministic inspection scripts require Python 3.9+ and optional ffmpeg/ffprobe.
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Motion Design Enrichment

Motion must explain, orient, reward, or embody. Decorative movement alone is not enough.

## Choose the medium

Read [references/motion-decision.md](references/motion-decision.md).

Use, in order of preference:

1. No motion when state is already clear.
2. CSS/native transitions for opacity, position, scale, color, and simple geometry.
3. SVG/canvas/WebGL for interactive procedural graphics.
4. Generated video for complex physical motion, fluid/material effects, cinematic transformation, or interpolation between designed keyframes that would be costly or implausible in code.

Do not use generated video for buttons, menus, form state, charts, focus, loading indicators, or ordinary navigation.

## Motion brief

For each motion moment, specify:

- User action or system event.
- What changes and what remains anchored.
- Communication purpose.
- Start and end states.
- Duration, easing, and interruption behavior.
- Loop behavior, if any.
- Reduced-motion alternative.
- Loading and poster behavior.
- Performance budget.
- Success evidence.

Use `assets/motion-brief.template.json`.

## Generated animated graphics

When generated video is justified:

1. Resolve the video provider through `xenia-media-router`. The explicit current request wins, followed by project and user preferences. Verify support for video, references, duration, format, rights, and billing/auth separately.
2. If the selected capability is unavailable, stop at a production-ready motion brief or offer an available alternative when the user needs the asset unblocked. Do not claim an image provider supports video without checking.
3. Design the still composition first.
4. Generate or capture a clean initial frame.
5. Specify physical action, camera stability, material behavior, loop point, and background strategy.
6. For transparent-looking overlays, use a solid key background or a matting workflow. For refraction or reflected light, render over the intended environment before matting when the effect depends on that environment.
7. Inspect frames, not only playback. Use the deterministic tools below.
8. Export a poster frame and a reduced-motion still.
9. Encode for the target platform and test decoding, autoplay policy, memory, and bandwidth.

## Keyframe interpolation and scroll scrubbing

- Keep camera, object identity, lighting, scale, and background consistent between keyframes.
- Seed each next segment from the actual final frame of the previous segment when continuity matters.
- Map scroll or gesture progress deterministically to media time.
- Clamp progress, debounce layout reads, and pause work offscreen.
- Provide keyboard/nonscrub navigation and reduced-motion state changes.
- Do not let a transition prevent direct access to content.

## Deterministic inspection

```bash
python scripts/video_tools.py probe asset.mp4 --out probe.json
python scripts/video_tools.py contact-sheet asset.mp4 --out contact-sheet.png --frames 12
```

`probe` requires `ffprobe`; `contact-sheet` requires both `ffprobe` and `ffmpeg`.

## Verification

Check first, middle, and last frames; loop seam; object consistency; text artifacts; alpha/key edges; poster frame; mobile crop; reduced motion; CPU/GPU load; and interaction interruption. Record why generated video was used instead of code.
