---
name: xenia-music-enrichment
description: Directs purposeful music and sound design for visual experiences, including cues, stems, loops, transitions, and listening verification. Use when sound carries identity, pacing, feedback, atmosphere, or a defining moment; do not add audio as decoration.
license: MIT
metadata:
  suite: xenia-design
  version: "1.0.0"
  role: design-technique
---

# Xenia Music Design Enrichment

Treat sound as part of the same art direction as image and motion. Define the emotional job, sonic world, timing, and accessibility behavior before choosing a generation or editing tool.

## Cue brief

For each cue record: event or user action; emotional and product purpose; duration; loop or one-shot behavior; musical language, tempo, key, instrumentation, texture, and dynamics; relationship to visual transitions; stem requirements; start/end and loop points; loudness target; file format; licensing/rights; reduced-sensory alternative; and the exact verification evidence.

Prefer reusable stems (music, rhythm, texture, accent) when the experience needs adaptive mixing. Use short, seamless loops for ambient beds and one-shots for feedback. Never encode critical information only in sound.

For experiential work, compose with the director before the brief freezes. Declare who owns time: fixed soundtrack/timeline, scroll/scrub, user action, or exploration/simulation. Specify holding, reversal, jumps, overlapping cues, tab suspension and resumption; avoid restarting or piling up sound on every input. Align anticipation, impact, release and rest with visual attention. Music is optional; intentional silence may be the strongest choice.

## Provider routing and production

Use `xenia-media-router` to resolve `music` preferences. The chosen capability may be a built-in skill, MCP server, installed CLI, local synthesizer/editor, or user-selected service. The current explicit request wins. Verify availability, supported duration/format/stems, rights, and billing/auth independently. The router does not assume that an image/video provider also supports standalone music.

Keep a shared art-direction record with image and video work: references, palette, material vocabulary, rhythm, transition grammar, iteration notes, and a manifest linking each output to its prompt/brief and source inputs. If no suitable capability is available, return a production-ready cue brief and edit plan.

## Verification

Inspect the actual rendered mix and every required stem. Check loop seams, clipping, silence, loudness, timing against visual events, mobile/small-speaker translation, captions or transcript needs, reduced-motion/reduced-sensory behavior, and user controls. Do not autoplay audio. Playback must begin only after a user action and must provide pause, stop, volume, and mute controls.

Return the cue inventory, prompts or edit instructions, provider and capability evidence, saved files, manifest, and listening checks. Record a skip rationale when audio does not earn its place.
