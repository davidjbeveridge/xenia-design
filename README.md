<div align="center">

<img src="site/assets/coral-hero.png" alt="Xenia's living idea: an original pearl-pink coral colony in dark water" width="100%" />

# Xenia Design

### Make something that stays with people.

A creative partner for your coding agent.<br>
From a striking first idea to a visual experience worth keeping.

[Get started](#get-started) · [Explore the toolkit](#one-invocation-a-whole-studio) · [Preview the website](#preview-the-website) · [Installation guide](INSTALL.md)

</div>

---

## More than a better-looking first draft

Xenia helps your agent explore distinctive directions, make real visual experiments, and carry the strongest idea through implementation.

It works across websites, applications, presentations, campaigns and cross-media identities. A simple composition can be extraordinary. An immersive world can still be useful. Neither is an excuse to lose the user's task.

**Creative range. Production discipline. Your tools.**

- **Explore beyond the obvious.** Concept-first and material-first experiments, a 50-reference research library, and reproducible variation.
- **Keep what makes it yours.** Existing identity and ambitious execution are independent decisions—not opposing goals.
- **Compose the whole encounter.** Image, type, movement, interaction, sound and moments of rest belong to the same direction.
- **Protect the strongest version.** Preserve source, assets and rendered evidence before refinement. “Cleaner” is not automatically better.
- **Verify what actually happened.** Inspect the result, compare variants and test the experience. A successful build or a high self-score is not artistic proof.

## Get started

Python 3 is enough to install the suite and run most of its local helpers. Clone access is required while this repository is private.

```bash
git clone git@github.com:davidjbeveridge/xenia-design.git
cd xenia-design
python3 install.py --target codex-user
```

Then ask your agent:

```text
$xenia Make this an extraordinary visual experience.
Keep our identity. Explore broadly. Preserve the strongest version.
```

**`$xenia` routes to the design director.** You do not have to remember the specialist skills.

Start smaller when that is the job:

```text
$xenia Polish this checkout without changing its behavior.
$xenia Help me set up this project with my existing tools and brand.
$xenia Create a coherent identity across our website, deck and launch assets.
```

For repository-scoped installation, Claude Code, upgrades and optional dependencies, see [Installation](INSTALL.md). Existing installations are not overwritten unless you explicitly use `--force`.

## One invocation. A whole studio.

The suite contains 25 namespaced skills plus the `xenia` entry point. Specialists are also directly callable.

| When you need… | Start here |
|---|---|
| Direction and end-to-end ownership | `$xenia` → `xenia-design-director` |
| Tool onboarding or project setup | `xenia-project-setup` |
| A durable identity across media | `xenia-multimodal-system` |
| New directions and greater creative range | `xenia-direction-explorer`, `xenia-ambition-amplifier`, `xenia-creative-seeds` |
| Vague feedback like "make it pop" on existing work | `xenia-make-it-pop` |
| Real experiments and preserved variants | `xenia-experience-lab` |
| An executable design contract | `xenia-brief-forge` |
| Images, motion or music | `xenia-media-router` and the enrichment skills |
| A sharper, more deliberate finish | `xenia-critic-loop`, `xenia-subtraction`, `xenia-ai-tell-audit`, `xenia-ui-smell-repair`, `xenia-copy-polish` |
| Rendered evidence and a handoff decision | `xenia-web-proof`, `xenia-production-gate` |

The director scales the process to the task. A small fix stays small. A flagship experience gets room to explore.

### Ambition expansion

`xenia-ambition-amplifier` uses [Prompt Ambition Expander](https://github.com/davidjbeveridge/prompt-ambition-expander) before concept generation. It evaluates **Altitude, Depth, Range, and Speed**, keeps the useful upgrades within the brief's constraints, then continues into Xenia's design exploration and proof. The combined prompt is bundled at a pinned revision, so no separate installation or network access is required. See [the integration and source revision](skills/xenia-ambition-amplifier/references/ambition-protocol.md#prompt-expansion).

## Make It Pop

Say it about a whole piece or a selected element, in any medium:

```text
$xenia Make it pop.
$xenia Make this book cover pop. Keep the title and author unchanged.
$xenia Make only this icon pop. Leave the rest of the interface alone.
$xenia-make-it-pop Make this title sequence much more arresting.
```

[Make It Pop](skills/xenia-make-it-pop/SKILL.md) inspects the actual work before deciding whether to **reimagine** a weak foundation, **recompose** a failing presentation, or **amplify** an already strong design. It uses real randomness to explore unusually broad alternatives, decides what deserves attention, and protects the defining idea through refinement. The target is a conspicuous increase in impact—not saturation, glow, or animation by default.

Scope stays independent of intensity. Explicit identity constraints, "a little", "no motion", and "show options first" still apply. Print, imagery, presentations, audiovisual work, and focused components are not forced into website conventions. The director recognizes the phrase in design-feedback context; the specialist remains explicitly callable rather than enabling all leaf skills implicitly.

See [evaluation scenarios](skills/xenia-make-it-pop/references/acceptance.md) for the before/after review cases. Structural checks verify packaging and instructions; actual creative success requires inspecting the result.

## Repair UI smells

```text
$xenia Fix the AI UI smells in this interface without changing behavior.
$xenia-ui-smell-repair Audit and repair unnecessary decoration and misleading copy.
```

[UI Smell Repair](skills/xenia-ui-smell-repair/SKILL.md) requires contextual semantic review and visual inspection of actual screenshots, uses source signals as supplemental leads, and implements targeted repairs. It preserves useful states, accessibility, and intentional identity rather than enforcing a universal minimalist aesthetic.

## Bring the tools you already use

Choose providers separately for images, video and music. Xenia can route to built-in generation, an available skill, an MCP connection, a CLI, a local renderer or a hosted service.

Your explicit choice wins, followed by project and user preferences. Capability, authentication and cost are checked separately. Xenia does **not** silently switch you to a paid service, and a consumer subscription is not assumed to include API access.

No external generation service is needed for the local experiment, reference, archive and validation tools.

## A workflow that leaves evidence

**Discover → Experiment → Compose → Build → Compare → Refine**

The stages are adaptable, not a ceremony. Keep project facts fixed, make the defining moment real, then build out the experience. Compare important changes under matching conditions. If sound or behavior carries the idea, a screenshot is not enough.

An existing project system remains authoritative. Creating a new durable system is optional. Publishing, spending and account permissions stay separate from creative decisions.

## Preview the website

The [landing page](site/index.html) is a lightweight, self-contained site. No build step, external fonts, analytics or generation API is required.

From the repository:

```bash
python3 -m http.server 8766 --bind 127.0.0.1 --directory site
```

Open [the local preview](http://127.0.0.1:8766). This serves a preview on your machine; it does not publish the site.

## Develop and verify

```bash
python3 validate_suite.py
python3 -m unittest discover -s tests -v
shasum -a 256 -c SHA256SUMS
```

Tests verify the tools and their contracts—not a promise that every output is world-class. Judge the work in its actual medium.

<details>
<summary><strong>Migration from visual-design-skills</strong></summary>

The GitHub project is now `xenia-design`. All shipped specialist skills use the `xenia-` namespace; `xenia` is the short entry point.

Update an existing checkout:

```bash
git remote set-url origin git@github.com:davidjbeveridge/xenia-design.git
```

Back up customized installed skills before upgrading. Existing project contracts and saved provider preferences remain supported; a rename must not reinvent your brand or forget your tools. See [Installation](INSTALL.md) for migration details.

</details>

---

MIT licensed. Created by [David Beveridge](https://github.com/davidjbeveridge).<br>
Research and integrated-project provenance: [NOTICE.md](NOTICE.md).

## 3.1: Discover, Design, Deliver, Feedback

Use Studio to explore and select together, or Autopilot for delegated complete execution. Xenia now includes discovery, design research, visual metaphor, naming, and iconography alongside its existing production skills. The sequence scales from a single component to cross-media identity without requiring every technique everywhere.

See [the 3.1 release notes](docs/RELEASE-3.1.0.md) and [the director workflow](skills/xenia-design-director/references/workflow.md). Concepts, prototypes, and production deliverables carry distinct evidence and asset requirements. The installer still resolves the full `$xenia` dependency closure.
