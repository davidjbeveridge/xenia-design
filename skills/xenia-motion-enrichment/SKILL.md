---
name: xenia-motion-enrichment
description: Art-direct and integrate meaningful video, 2D motion, 3D, interactive media, and fluid transitions with accessible, performant alternatives. Use examples or visual metaphors instead of arbitrary movement.
license: MIT
metadata:
  suite: xenia-design
  version: "3.1.0"
---

# Xenia Motion and Interactive Media

Plan time and behavior as part of the whole experience. Motion can explain, orient, embody a metaphor, demonstrate, reward, or delight. It need not be subtle, but it must not compete with the message or block the primary task.

## Select treatments together

Read [the motion decision guide](references/motion-decision.md) and `xenia-visual-metaphor`. Compare recordings/product demos, supplied or licensed footage, generated video, code-native 2D transitions, and 3D scenes. None is mandatory; no medium wins merely because it is easier to produce. A static treatment is valid where it serves the brief.

For each moment specify meaning/example, trigger, anchored elements, start/end/intermediate states, duration/easing, continuity, interruption/reversal, playback/loop, user control, reduced-motion and silent alternatives, touch/keyboard behavior, poster/loading/failure, performance budget, and success evidence. Reuse `assets/motion-brief.template.json` and add relevant source/rights and delivery-stage fields.

## Video and generation

Read `xenia-media-router`; discover verified video capability separately from image capability. Respect explicit provider, auth, cost, upload/privacy and rights constraints. Use generation for a fitting example or metaphor, not only when code is impossible. Use recorded/supplied/stock video where stronger. Design the still composition and storyboard first; keep objects, camera, lighting, material, scale, and background coherent. Preserve actual final/initial frames when chaining shots.

Integrate with explicit playback or user-driven time such as scroll/scrub/pointer where appropriate. A video cannot render arbitrary viewpoints merely because pointer movement is available. Choose prerecorded viewpoints, compositing, or a real 3D scene when needed. Clamp time, wait for metadata, handle seeking/buffering and unsupported autoplay, provide nonscrub navigation, and suspend offscreen work. Do not trap scrolling or hide information when media fails.

If production capability/footage is missing, show a labeled representative poster or storyboard with intended sequence, duration, aspect, interaction, mobile/reduced-motion treatment, and replacement instructions. Do not fake a working player. A completed concept is not completed footage.

## 3D and coordinated motion

Use a coherent metaphor/example, designed camera/light/materials, purposeful choreography, and meaningful interaction rather than a random rotating primitive. For web, Three.js and GSAP/ScrollTrigger are available techniques; inspect installed versions and official documentation. Prefer existing project tools when suitable. For native, print, slides, and video use medium-appropriate equivalents rather than forcing a web stack.

Coordinate 2D and 3D emphasis for headings, keywords, navigation, and calls to action as a hierarchy. Plan rest and transitions between sections/states. Handle resize, touch, keyboard, interruption, teardown, disposed GPU resources, GPU/context failure, and reduced motion. Keep controls and text semantic and code-native. Delight may be precise feedback rather than movement everywhere.

## Verify actual time

Use `scripts/video_tools.py probe` and `contact-sheet` for deterministic checks, then inspect real playback and interactions. Stills do not prove timing, responsiveness, loop quality, or audio. Check first/middle/last, loop seams, artifacts, consistency, crops, fallback, decoding, CPU/GPU/bandwidth, and interruption. For sound use `xenia-music-enrichment` and actual listening evidence.

Record provider/interface, inputs, rights, prompt/source lineage, outputs, poster/reduced-motion assets, integration, and inspected evidence. Never report an unavailable playback/listening check as passed.
