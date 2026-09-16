#!/usr/bin/env python3
"""Create a non-destructive draft visual-design-system package in a project."""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path


SYSTEM_DIR = ".visual-design-system"
ENTRYPOINT = "VISUAL_DESIGN_SYSTEM.md"
MODULES = (
    "01-brief-and-decisions.md",
    "02-identity-foundations.md",
    "03-visual-language.md",
    "04-voice-and-messaging.md",
    "05-imagery-illustration-motion.md",
    "06-collateral-architecture.md",
    "07-production-specs.md",
)
PLAYBOOKS = {
    "documents": "One-pagers, briefs, proposals, reports, and case studies.",
    "slides": "Decks, slide masters, and presentation specimens.",
    "email-social": "Email, newsletter, social, event, and web-graphic assets.",
    "print": "Printed collateral and press-ready production assets.",
    "data-visuals": "Charts, tables, diagrams, and evidence graphics.",
    "motion": "Video, motion, animated, or event-screen collateral.",
    "native-workspaces": "Notion, Airtable, or other native collaboration templates.",
}
ROUTE_ALIASES = {
    "documents": "`document`, `brief`, `one-pager`, `proposal`, `report`, or `case-study`",
    "slides": "`deck` or `slide`",
    "email-social": "`email`, `newsletter`, `social`, `event`, or `web-graphic`",
    "print": "`print`",
    "data-visuals": "`chart` or `diagram`",
    "motion": "`motion` or `video`",
    "native-workspaces": "`native-workspace`",
}


def die(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(2)


def safe_relative(value: str, label: str) -> Path:
    path = Path(value)
    if path.is_absolute() or ".." in path.parts or not value.strip():
        die(f"{label} must be a non-empty path inside the project")
    return path


def clean_text(value: str, label: str) -> str:
    result = value.strip()
    if not result:
        die(f"{label} cannot be empty")
    return result


def parse_routes(value: str) -> list[str]:
    routes = [item.strip() for item in value.split(",") if item.strip()]
    if not routes:
        die("--routes must list one or more collateral routes")
    unknown = sorted(set(routes) - set(PLAYBOOKS))
    if unknown:
        die(f"unknown --routes value(s): {', '.join(unknown)}")
    if len(set(routes)) != len(routes):
        die("--routes cannot contain duplicates")
    return routes


def assert_project_path(project: Path, path: Path, label: str) -> None:
    """Reject direct or ancestor symlinks that would write outside the project."""
    try:
        relative = path.absolute().relative_to(project)
    except ValueError:
        die(f"{label} is not inside the project: {path}")
    current = project
    for component in relative.parts:
        current = current / component
        if current.is_symlink():
            die(f"{label} must not traverse a symlink: {current}")
    try:
        resolved = path.resolve()
        resolved.relative_to(project)
    except (OSError, ValueError):
        die(f"{label} resolves outside the project: {path}")


def write_if_missing(project: Path, path: Path, content: str, created: list[Path], preserved: list[Path]) -> None:
    assert_project_path(project, path, "starter file")
    if path.exists():
        preserved.append(path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    created.append(path)


def module_template(index: int, title: str) -> str:
    sections = {
        1: """## Inputs and evidence

- Approved references: [[list verified sources and what each establishes]]
- Audience and context: [[audience, task, and decision context]]
- Required modalities: [[selected media and ownership boundaries]]
- Explicit preferences and exclusions: [[what to preserve and avoid]]

## Direction decision

- State: `[[draft | direction_review | selected]]`
- Selected direction: [[name and concise visual thesis]]
- Why it won: [[user-confirmed rationale]]
- Rejected traits: [[specific qualities to avoid]]
- Open decisions: [[only genuine remaining decisions]]
""",
        2: """## Canonical tokens

| Role | Canonical value | Use | Format override |
| --- | --- | --- | --- |
| [[color/type/spacing role]] | [[value]] | [[where it applies]] | [[documented exception or none]] |

## Canonical assets

| Asset | Path | Source/rights | Replacement rule |
| --- | --- | --- | --- |
| [[asset]] | [[stable project-relative path]] | [[owner/license/provenance]] | [[how to update once]] |

Do not embed copies of canonical marks, portraits, icons, or generated imagery in templates.
""",
        3: """## Visual grammar

- Hierarchy: [[display, reading, utility, and data roles]]
- Composition: [[grid, margins, rhythm, density, and alignment]]
- Graphic language: [[rules, shapes, texture, illustration, iconography]]
- Data visuals: [[semantic palette, labels, non-color cues, and when to use tables]]
- Responsive or format translation: [[what is invariant and what adapts]]

## Approved components and specimens

| Component | Purpose | Source/specimen | Allowed variants |
| --- | --- | --- | --- |
| [[component]] | [[purpose]] | [[path]] | [[rules]] |
""",
        4: """This module coordinates visual hierarchy with approved language; it does not replace a product-marketing or copy strategy.

- Voice qualities that affect visual treatment: [[qualities]]
- Message hierarchy or labels: [[approved copy constraints]]
- Claims and proof boundary: [[what needs source or review]]
- Metadata, captions, alt-text, and naming conventions: [[rules]]
""",
        5: """## Imagery and illustration

- Subject matter and composition: [[rules]]
- Photography, illustration, icon, and generated-media policy: [[rules]]
- Rights/provenance record: [[where it lives]]
- Cropping and safe-area rules: [[rules]]

## Motion, if selected

- Pacing, motion vocabulary, reduced-motion behavior, captions, and export requirements: [[rules or explicitly out of scope]]
""",
        6: """## Approved modality matrix

| Modality | Audience/use | Editable template | Rendered reference | Required checks |
| --- | --- | --- | --- | --- |
| [[modality]] | [[use]] | [[source path]] | [[preview path]] | [[checks]] |

Separate owned/canonical collateral from client, campaign, or engagement templates. Do not call a modality supported until it has an editable source and a rendered, inspected example.
""",
        7: """## Shared release rules

- Accessibility: [[contrast, semantics, alt text, captions, reading order]]
- Asset rights: [[source/provenance, licensing, approvals]]
- Naming and versions: [[path and naming convention]]
- Approval/review: [[owner, evidence, and release state]]

## Format-specific production rules

- Print: [[trim, bleed, safe area, color mode, fonts]]
- Slides/documents: [[rendering and inspection process]]
- Digital/email/social: [[target dimensions, client/browser checks, fallbacks]]
- Motion: [[render, caption, audio, title-safe checks or out of scope]]
""",
    }
    return f"# {index:02d} {title}\n\n" + textwrap.dedent(sections[index]).strip() + "\n"


def entrypoint(system_name: str, brand_name: str, system_dir: Path, routes: list[str]) -> str:
    route_lines = "\n".join(f"- `{route}` — {PLAYBOOKS[route]}" for route in routes)
    return textwrap.dedent(
        f"""\
        # {system_name}

        **Brand:** {brand_name}
        **State:** `draft` — this is a starter structure, not release proof.

        This file is the static entrypoint for agents creating or revising brand collateral. Read it directly from disk; do not require a local site or gallery to understand the system.

        ## Required reading

        1. `{system_dir}/MANIFEST.json` — scope, selection state, and authoritative records.
        2. `{system_dir}/01-brief-and-decisions.md` — verified inputs, selected direction, and exclusions.
        3. `{system_dir}/02-identity-foundations.md` and `03-visual-language.md` — tokens, assets, and cross-medium grammar.
        4. `{system_dir}/06-collateral-architecture.md` and `07-production-specs.md` — approved artifact families and release rules.

        ## Fast route for new collateral

        Use `{system_dir}/agent-harness/SKILL.md`. It chooses the correct playbook, template, source/export location, and quality checks. It is a router; the modules above remain the visual source of truth.

        ## Approved collateral routes

        __ROUTES__

        ## Working rules

        - Use registered assets and tokens; do not recreate them locally.
        - Start from the nearest approved editable template.
        - Render and inspect the real target medium before calling an artifact approved.
        - Record the editable source, preview/export, and QA evidence in `MANIFEST.json`.
        - Treat drafts, templates, live integrations, and published outputs as different states.
        """
    ).replace("__ROUTES__", route_lines)


def manifest(system_name: str, brand_name: str, entrypoint_name: str, system_dir: Path, routes: list[str]) -> str:
    content = {
        "schema_version": 1,
        "system_name": system_name,
        "brand_name": brand_name,
        "state": "draft",
        "entrypoint": entrypoint_name,
        "system_directory": str(system_dir),
        "selected_direction": {
            "id": "[[selected-direction-id]]",
            "name": "[[selected direction name]]",
            "rationale": "[[user-confirmed rationale]]",
        },
        "required_modalities": [],
        "supported_routes": routes,
        "route_modalities": {route: [] for route in routes},
        "source_of_truth": list(MODULES),
        "assets": [],
        "artifacts": [],
        "decisions": [],
    }
    return json.dumps(content, indent=2) + "\n"


def harness_skill(entrypoint_name: str, system_dir: Path, routes: list[str]) -> str:
    route_lines = "\n".join(f"- {ROUTE_ALIASES[route]} → `playbooks/{route}.md`" for route in routes)
    return textwrap.dedent(
        f"""\
        ---
        name: on-brand-collateral
        description: Create or revise project collateral through the canonical visual design system and its approved templates. Use for project collateral, not product UX work.
        ---

        # On-brand collateral harness

        Read `{entrypoint_name}` and `{system_dir}/MANIFEST.json` before choosing a route. Then read the matching playbook in this directory.

        If the Xenia Design suite is installed, use its xenia-design-director in Extend mode for artifact work; do not call this harness recursively through the director. The project rules here remain authoritative. Reuse shared brief, critique, enrichment and production tools instead of defining another creative workflow. Resolve provider preferences through xenia-media-router before generation; missing tools require setup or an explicit scoped alternative, not invented commands. For onboarding/checks use xenia-project-setup. Tool preferences do not authorize spending or publication.

        ## Fast routes

        __ROUTES__

        If a requested route is not listed above or approved in the manifest, do not invent a new visual treatment. Extend the system deliberately, with a selection/approval record and a representative rendered specimen.

        Always preserve an editable source, generate the required preview/export, run `checks.md`, and update the manifest record. A template or local preview is not a live publication or third-party integration.
        """
    ).replace("__ROUTES__", route_lines)


def playbook(name: str, purpose: str, entrypoint_name: str, system_dir: Path) -> str:
    title = name.replace("-", " ").title()
    return textwrap.dedent(
        f"""\
        # {title} playbook

        **Use for:** {purpose}

        ## Read first

        - `{entrypoint_name}`
        - `{system_dir}/MANIFEST.json`
        - `{system_dir}/02-identity-foundations.md`
        - `{system_dir}/03-visual-language.md`
        - `{system_dir}/06-collateral-architecture.md`
        - `{system_dir}/07-production-specs.md`

        ## Project-specific route

        - Approved template(s): [[replace with stable source paths or state not yet supported]]
        - Editable output location: [[replace with project path]]
        - Rendered/export location: [[replace with project path]]
        - Required medium checks: [[replace with actual checks]]
        - Manifest record fields: `id`, `route`, `modality`, `status`, `source`, `preview`, `qa.record`, `qa.checks`
        - Route scope: add the artifact modality to `route_modalities.{name}` in `MANIFEST.json`.

        Do not use this playbook as permission to create live accounts, publish, send email, or alter a third-party workspace. Obtain the authorization that applies to that action.
        """
    )


def checks(entrypoint_name: str, system_dir: Path) -> str:
    return textwrap.dedent(
        f"""\
        # Collateral harness checks

        Before handoff:

1. Read `{entrypoint_name}` and confirm the request and modality are approved in `{system_dir}/MANIFEST.json`.
2. Re-read the selected direction, token, asset, and exclusion rules.
3. Use the nearest canonical template; keep the editable source.
4. Render/export in the actual target medium and visually inspect it.
5. Apply the medium-specific checks in `{system_dir}/07-production-specs.md`.
6. Store the preview/export and a project-relative QA evidence record; record their paths and completed checks in the manifest.
7. Report the state honestly: draft, template, rendered reference, live integration, or published asset.
        """
    )


def preflight(system_dir: Path) -> str:
    return textwrap.dedent(
        f"""\
        # Visual design system preflight

## Shared

- [ ] Selected direction and explicit exclusions match `01-brief-and-decisions.md`.
- [ ] Tokens and canonical assets resolve from `02-identity-foundations.md`.
- [ ] Hierarchy, layout, and imagery follow `03-visual-language.md`.
- [ ] Source is editable and preview/export is rendered at the target medium.
- [ ] No asset, claim, or license provenance is assumed.

## Format checks

- [ ] Dimensions, safe areas, crop, overflow, and typography are visually inspected.
- [ ] Color is not the only meaning-bearing cue in charts, diagrams, or status.
- [ ] Accessibility/semantics, alt text, captions, and reading order are handled when relevant.
- [ ] Print, slide, document, email, responsive, or motion production checks are satisfied per `07-production-specs.md`.
- [ ] Artifact record in `MANIFEST.json` contains its source, preview/export, state, and QA evidence.
        """
    )


def pointer_block(entrypoint_name: str, system_dir: Path) -> str:
    return textwrap.dedent(
        f"""

        <!-- visual-design-system:start -->
        ## Visual design system

        Before creating or revising brand collateral, read `{entrypoint_name}`. Use `{system_dir}/agent-harness/SKILL.md` for project-approved on-brand collateral routes.
        <!-- visual-design-system:end -->
        """
    ).lstrip()


def append_pointer(project: Path, path: Path, block: str, updated: list[Path]) -> None:
    assert_project_path(project, path, "agent instruction file")
    existing = path.read_text(encoding="utf-8")
    if "<!-- visual-design-system:start -->" in existing:
        return
    separator = "" if not existing or existing.endswith("\n") else "\n"
    path.write_text(existing + separator + "\n" + block, encoding="utf-8")
    updated.append(path)


def create_cursor_rule(project: Path, entrypoint_name: str, system_dir: Path, created: list[Path]) -> None:
    rules_dir = project / ".cursor" / "rules"
    if not rules_dir.is_dir():
        return
    assert_project_path(project, rules_dir, "Cursor rules directory")
    rule = rules_dir / "visual-design-system.mdc"
    if rule.exists():
        return
    assert_project_path(project, rule, "Cursor rule")
    content = textwrap.dedent(
        f"""\
        ---
        description: Use the project visual design system for collateral.
        globs: ["**/*"]
        alwaysApply: false
        ---

        Before creating or revising brand collateral, read `{entrypoint_name}`. Use `{system_dir}/agent-harness/SKILL.md` for approved on-brand collateral routes.
        """
    )
    rule.write_text(content, encoding="utf-8")
    created.append(rule)


def create_adapters(project: Path, entrypoint_name: str, system_dir: Path, created: list[Path]) -> None:
    parents = (project / ".codex" / "skills", project / ".claude" / "skills", project / ".agents" / "skills")
    content = textwrap.dedent(
        f"""\
        ---
        name: on-brand-collateral
        description: Follow this project's visual design system when creating collateral.
        ---

        Read `{entrypoint_name}` and `{system_dir}/agent-harness/SKILL.md` at the project root. The latter is the canonical project-local collateral harness; do not duplicate its rules here.
        """
    )
    for parent in parents:
        if not parent.is_dir():
            continue
        assert_project_path(project, parent, "agent skill directory")
        adapter = parent / "on-brand-collateral" / "SKILL.md"
        if adapter.exists():
            continue
        assert_project_path(project, adapter, "agent skill adapter")
        adapter.parent.mkdir(parents=True, exist_ok=True)
        adapter.write_text(content, encoding="utf-8")
        created.append(adapter)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", help="existing target project directory")
    parser.add_argument("--system-dir", default=SYSTEM_DIR, help="relative system directory")
    parser.add_argument("--entrypoint", default=ENTRYPOINT, help="relative root Markdown entrypoint")
    parser.add_argument("--system-name", required=True, help="human-facing system name")
    parser.add_argument("--brand-name", required=True, help="brand or organization name")
    parser.add_argument("--routes", required=True, help=f"comma-separated routes: {', '.join(PLAYBOOKS)}")
    parser.add_argument("--update", action="store_true", help="create missing starter files without replacing existing files")
    parser.add_argument("--wire-existing-agent-files", action="store_true", help="append marked pointers to existing agent instruction files")
    parser.add_argument("--create-supported-adapters", action="store_true", help="create thin local adapters only under existing agent skill directories")
    args = parser.parse_args()

    project = Path(args.project).expanduser().resolve()
    if not project.is_dir():
        die(f"project directory does not exist: {project}")
    system_dir = safe_relative(args.system_dir, "--system-dir")
    if system_dir == Path("."):
        die("--system-dir must name a project subdirectory")
    entrypoint_name = safe_relative(args.entrypoint, "--entrypoint")
    if len(entrypoint_name.parts) != 1 or entrypoint_name.suffix.lower() != ".md":
        die("--entrypoint must be a Markdown filename at the project root")
    system_name = clean_text(args.system_name, "--system-name")
    brand_name = clean_text(args.brand_name, "--brand-name")
    routes = parse_routes(args.routes)

    system = project / system_dir
    entrypoint_path = project / entrypoint_name
    assert_project_path(project, system, "system directory")
    assert_project_path(project, entrypoint_path, "root agent entrypoint")
    if (system.exists() or entrypoint_path.exists()) and not args.update:
        die("system directory or entrypoint already exists; use --update to add only missing starter files")
    if entrypoint_path.exists() and args.update:
        if not entrypoint_path.is_file():
            die("existing entrypoint is not a file")
        existing_entrypoint = entrypoint_path.read_text(encoding="utf-8")
        if str(system_dir / "MANIFEST.json") not in existing_entrypoint or str(system_dir / "agent-harness" / "SKILL.md") not in existing_entrypoint:
            die("existing entrypoint is not wired to this package; adopt it with xenia-project-setup instead of creating a competing system")

    created: list[Path] = []
    preserved: list[Path] = []
    updated: list[Path] = []
    system.mkdir(parents=True, exist_ok=True)
    for asset_dir in (system / "assets" / "canonical", system / "assets" / "source", system / "assets" / "exports"):
        assert_project_path(project, asset_dir, "asset directory")
        asset_dir.mkdir(parents=True, exist_ok=True)

    files = {
        entrypoint_path: entrypoint(system_name, brand_name, system_dir, routes),
        system / "MANIFEST.json": manifest(system_name, brand_name, str(entrypoint_name), system_dir, routes),
        system / "README.md": f"# {system_name}\n\nRead `{entrypoint_name}` first. This directory contains the project-local visual design system and collateral harness.\n",
        system / MODULES[0]: module_template(1, "Brief and decisions"),
        system / MODULES[1]: module_template(2, "Identity foundations"),
        system / MODULES[2]: module_template(3, "Visual language"),
        system / MODULES[3]: module_template(4, "Voice and messaging"),
        system / MODULES[4]: module_template(5, "Imagery, illustration, and motion"),
        system / MODULES[5]: module_template(6, "Collateral architecture"),
        system / MODULES[6]: module_template(7, "Production specifications"),
        system / "templates" / "README.md": "# Editable templates\n\nAdd only approved editable sources, grouped by selected modality. Register each source and its rendered reference in `../MANIFEST.json`.\n",
        system / "examples" / "README.md": "# Rendered references\n\nStore inspected representative renders here, grouped by modality. These are proof of the source template at the time recorded in `../MANIFEST.json`.\n",
        system / "assets" / "README.md": "# Canonical assets\n\nUse `canonical/` for approved reusable assets, `source/` for editable originals, and `exports/` for derived delivery formats. Register provenance and replacement rules in `02-identity-foundations.md`.\n",
        system / "qa" / "visual-preflight.md": preflight(system_dir),
        system / "agent-harness" / "SKILL.md": harness_skill(str(entrypoint_name), system_dir, routes),
        system / "agent-harness" / "checks.md": checks(str(entrypoint_name), system_dir),
    }
    for name in routes:
        purpose = PLAYBOOKS[name]
        files[system / "agent-harness" / "playbooks" / f"{name}.md"] = playbook(name, purpose, str(entrypoint_name), system_dir)
    for path, content in files.items():
        write_if_missing(project, path, content, created, preserved)

    if args.wire_existing_agent_files:
        block = pointer_block(str(entrypoint_name), system_dir)
        for relative in ("AGENTS.md", "CLAUDE.md", "CURSOR.md", ".cursorrules"):
            candidate = project / relative
            if candidate.is_file():
                append_pointer(project, candidate, block, updated)
        create_cursor_rule(project, str(entrypoint_name), system_dir, created)

    if args.create_supported_adapters:
        create_adapters(project, str(entrypoint_name), system_dir, created)

    for label, paths in (("created", created), ("preserved", preserved), ("updated", updated)):
        if paths:
            print(f"{label}:")
            for path in paths:
                print(f"  {path.relative_to(project)}")
    print(f"Draft visual system is at {system.relative_to(project)}; complete bracketed values and real artifacts before release.")


if __name__ == "__main__":
    main()
