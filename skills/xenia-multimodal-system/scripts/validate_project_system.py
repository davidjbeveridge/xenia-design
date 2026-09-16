#!/usr/bin/env python3
"""Validate a project-local multimodal visual design system."""

from __future__ import annotations

import argparse
import json
import re
import sys
import zlib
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
ROUTES = {
    "documents",
    "slides",
    "email-social",
    "print",
    "data-visuals",
    "motion",
    "native-workspaces",
}
STATES = {"draft", "direction_review", "selected", "ready"}
PLACEHOLDER = re.compile(r"\[\[[^\]]+\]\]|\bTODO\b", re.IGNORECASE)
READY_ENTRYPOINT = re.compile(r"^\*\*State:\*\*\s+`ready`(?:\s|$)", re.MULTILINE)
PREVIEW_SUFFIXES = {".gif", ".jpeg", ".jpg", ".mov", ".mp4", ".pdf", ".png", ".svg", ".webm", ".webp"}
QA_SUFFIXES = {".json", ".md", ".txt"}


class Findings:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warning(self, message: str) -> None:
        self.warnings.append(message)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", help="target project directory")
    parser.add_argument("--system-dir", default=SYSTEM_DIR, help="relative system directory")
    parser.add_argument("--entrypoint", default=ENTRYPOINT, help="relative root Markdown entrypoint")
    parser.add_argument("--release", action="store_true", help="require a release-ready package with no placeholders")
    return parser.parse_args()


def inside_project(project: Path, relative: object, label: str, findings: Findings) -> Path | None:
    if not isinstance(relative, str) or not relative.strip():
        findings.error(f"{label} must be a non-empty project-relative path")
        return None
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        findings.error(f"{label} escapes the project: {relative!r}")
        return None
    candidate = project / path
    current = project
    for component in path.parts:
        current = current / component
        if current.is_symlink():
            findings.error(f"{label} must not traverse a symlink: {relative!r}")
            return None
    try:
        candidate.resolve().relative_to(project)
    except (OSError, ValueError):
        findings.error(f"{label} resolves outside the project: {relative!r}")
        return None
    return candidate


def require_file(path: Path, label: str, findings: Findings) -> bool:
    if path.is_symlink():
        findings.error(f"{label} must not be a symlink: {path}")
        return False
    if not path.is_file():
        findings.error(f"missing {label}: {path}")
        return False
    return True


def require_nonempty_file(path: Path, label: str, findings: Findings) -> bool:
    if not require_file(path, label, findings):
        return False
    if path.stat().st_size == 0:
        findings.error(f"{label} is empty: {path}")
        return False
    return True


def has_png_structure(path: Path, size: int) -> bool:
    """Check PNG chunk framing without loading an image-sized file into memory."""
    if size < 67:
        return False
    with path.open("rb") as handle:
        if handle.read(8) != b"\x89PNG\r\n\x1a\n":
            return False
        position = 8
        seen_ihdr = False
        seen_idat = False
        for index in range(128):
            if position + 12 > size:
                return False
            handle.seek(position)
            header = handle.read(8)
            length = int.from_bytes(header[:4], "big")
            chunk_type = header[4:]
            end = position + 12 + length
            if end > size:
                return False
            if index == 0:
                if chunk_type != b"IHDR" or length != 13:
                    return False
                handle.seek(position + 8)
                ihdr = handle.read(13)
                crc = int.from_bytes(handle.read(4), "big")
                width = int.from_bytes(ihdr[:4], "big")
                height = int.from_bytes(ihdr[4:8], "big")
                bit_depth, color_type, compression, filter_method, interlace = ihdr[8:]
                allowed_depths = {0: {1, 2, 4, 8, 16}, 2: {8, 16}, 3: {1, 2, 4, 8}, 4: {8, 16}, 6: {8, 16}}
                if (
                    width == 0
                    or height == 0
                    or bit_depth not in allowed_depths.get(color_type, set())
                    or compression != 0
                    or filter_method != 0
                    or interlace not in {0, 1}
                    or crc != (zlib.crc32(chunk_type + ihdr) & 0xFFFFFFFF)
                ):
                    return False
                seen_ihdr = True
            if chunk_type == b"IDAT":
                if length == 0:
                    return False
                seen_idat = True
            if chunk_type == b"IEND":
                if length != 0 or end != size:
                    return False
                handle.seek(position + 8)
                crc = int.from_bytes(handle.read(4), "big")
                return seen_ihdr and seen_idat and crc == (zlib.crc32(chunk_type) & 0xFFFFFFFF)
            position = end
    return False


def require_rendered_preview(path: Path, label: str, findings: Findings) -> None:
    """Reject empty, invalid, or implausible stand-ins for rendered visual proof."""
    if not require_nonempty_file(path, label, findings):
        return
    suffix = path.suffix.lower()
    if suffix not in PREVIEW_SUFFIXES:
        findings.error(f"{label} must be a rendered visual proof, not {suffix or 'an extensionless file'}")
        return
    size = path.stat().st_size
    with path.open("rb") as handle:
        prefix = handle.read(32_768)
        handle.seek(max(0, size - 1_024))
        trailer = handle.read(1_024)
    valid = False
    if suffix == ".png":
        valid = has_png_structure(path, size)
    elif suffix in {".jpg", ".jpeg"}:
        valid = size >= 128 and prefix.startswith(b"\xff\xd8") and trailer.endswith(b"\xff\xd9")
    elif suffix == ".webp":
        valid = size >= 64 and prefix.startswith(b"RIFF") and prefix[8:12] == b"WEBP"
    elif suffix == ".gif":
        valid = size >= 64 and prefix[:6] in {b"GIF87a", b"GIF89a"} and trailer.endswith(b";")
    elif suffix == ".svg":
        valid = size >= 96 and bool(re.search(r"<svg(?:\s|>)", prefix.decode("utf-8", errors="ignore"), re.IGNORECASE))
    elif suffix == ".pdf":
        valid = size >= 128 and prefix.startswith(b"%PDF-") and b"%%EOF" in trailer
    elif suffix in {".mp4", ".mov"}:
        valid = size >= 256 and prefix[4:8] == b"ftyp"
    elif suffix == ".webm":
        valid = size >= 256 and prefix.startswith(b"\x1a\x45\xdf\xa3")
    if not valid:
        findings.error(f"{label} does not look like a valid rendered {suffix.lstrip('.').upper()} file")


def require_qa_record(path: Path, identifier: str, findings: Findings) -> None:
    if not require_nonempty_file(path, f"artifact {identifier} QA record", findings):
        return
    if path.suffix.lower() not in QA_SUFFIXES:
        findings.error(f"artifact {identifier} QA record must be Markdown, text, or JSON")
        return
    try:
        with path.open("r", encoding="utf-8") as handle:
            text = handle.read(65_536)
    except UnicodeDecodeError:
        findings.error(f"artifact {identifier} QA record must be UTF-8 text")
        return
    lower = text.lower()
    if len(text.strip()) < 160 or "render" not in lower or "inspect" not in lower:
        findings.error(f"artifact {identifier} QA record must document a rendered visual inspection")
    if identifier and identifier.lower() not in lower:
        findings.error(f"artifact {identifier} QA record must identify the artifact")


def load_manifest(path: Path, findings: Findings) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        findings.error(f"invalid MANIFEST.json: {exc}")
        return None
    if not isinstance(data, dict):
        findings.error("MANIFEST.json must be a JSON object")
        return None
    return data


def check_placeholders(project: Path, text_paths: list[Path], findings: Findings) -> None:
    for path in dict.fromkeys(text_paths):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        match = PLACEHOLDER.search(text)
        if match:
            findings.error(f"unfinished placeholder in {path.relative_to(project)}: {match.group(0)}")


def check_manifest(
    project: Path,
    system: Path,
    entrypoint_name: str,
    manifest: dict,
    release: bool,
    findings: Findings,
) -> list[str]:
    if manifest.get("schema_version") != 1:
        findings.error("MANIFEST.json schema_version must be 1")
    state = manifest.get("state")
    if state not in STATES:
        findings.error(f"manifest state must be one of {sorted(STATES)}, got {state!r}")
    if manifest.get("entrypoint") != entrypoint_name:
        findings.error("manifest entrypoint does not match the validator --entrypoint")
    if manifest.get("system_directory") != str(system.relative_to(project)):
        findings.error("manifest system_directory does not match the validator --system-dir")

    direction = manifest.get("selected_direction")
    if not isinstance(direction, dict):
        findings.error("manifest selected_direction must be an object")
    elif release:
        for key in ("id", "name", "rationale"):
            value = direction.get(key)
            if not isinstance(value, str) or not value.strip() or PLACEHOLDER.search(value):
                findings.error(f"release manifest selected_direction.{key} must be completed")

    modalities = manifest.get("required_modalities")
    if not isinstance(modalities, list) or not all(isinstance(item, str) and item.strip() for item in modalities):
        findings.error("manifest required_modalities must be a list of non-empty strings")
        modalities = []
    if len(set(modalities)) != len(modalities):
        findings.error("manifest required_modalities contains duplicates")
    if release and len(modalities) < 2:
        findings.error("release package must declare at least two selected modalities")

    routes = manifest.get("supported_routes")
    if not isinstance(routes, list) or not routes or not all(isinstance(item, str) and item.strip() for item in routes):
        findings.error("manifest supported_routes must be a non-empty list of route names")
        routes = []
    if len(set(routes)) != len(routes):
        findings.error("manifest supported_routes contains duplicates")
    unknown_routes = sorted(set(routes) - ROUTES)
    if unknown_routes:
        findings.error(f"manifest supported_routes has unknown route(s): {', '.join(unknown_routes)}")
    valid_routes = [route for route in routes if route in ROUTES]
    route_modalities = manifest.get("route_modalities")
    if not isinstance(route_modalities, dict):
        findings.error("manifest route_modalities must map each supported route to modalities")
        route_modalities = {}
    unexpected_route_mappings = sorted(set(route_modalities) - set(valid_routes))
    if unexpected_route_mappings:
        findings.error(f"manifest route_modalities has unsupported route key(s): {', '.join(unexpected_route_mappings)}")
    for route in valid_routes:
        mapped = route_modalities.get(route)
        if not isinstance(mapped, list) or not all(isinstance(item, str) and item.strip() for item in mapped):
            findings.error(f"manifest route_modalities.{route} must be a list of modality names")
            continue
        if release and not mapped:
            findings.error(f"release manifest route_modalities.{route} must name at least one modality")
        for modality in mapped:
            if modality not in modalities:
                findings.error(f"manifest route_modalities.{route} contains a modality outside required_modalities: {modality!r}")
    if release:
        mapped_modalities = {
            modality
            for mapped in route_modalities.values()
            if isinstance(mapped, list)
            for modality in mapped
            if isinstance(modality, str)
        }
        for modality in modalities:
            if modality not in mapped_modalities:
                findings.error(f"release modality {modality!r} is not mapped to a supported route")

    declared_modules = manifest.get("source_of_truth")
    if not isinstance(declared_modules, list) or not all(isinstance(item, str) and item.strip() for item in declared_modules):
        findings.error("manifest source_of_truth must be a list of non-empty module paths")
    elif set(MODULES) - set(declared_modules):
        findings.error("manifest source_of_truth must include every core module")

    assets = manifest.get("assets")
    if not isinstance(assets, list):
        findings.error("manifest assets must be a list")
    else:
        for index, asset in enumerate(assets):
            if not isinstance(asset, dict):
                findings.error(f"assets[{index}] must be an object")
                continue
            for key in ("id", "path", "rights", "replacement"):
                value = asset.get(key)
                if not isinstance(value, str) or not value.strip() or (release and PLACEHOLDER.search(value)):
                    findings.error(f"assets[{index}].{key} must be a completed string")
            path = inside_project(project, asset.get("path"), f"assets[{index}].path", findings)
            if path and not path.is_file():
                findings.error(f"asset file is missing: {asset.get('path')}")

    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list):
        findings.error("manifest artifacts must be a list")
        artifacts = []
    seen: set[str] = set()
    covered: set[str] = set()
    covered_route_modalities: set[tuple[str, str]] = set()
    for index, artifact in enumerate(artifacts):
        if not isinstance(artifact, dict):
            findings.error(f"artifacts[{index}] must be an object")
            continue
        identifier = artifact.get("id")
        if not isinstance(identifier, str) or not identifier.strip():
            findings.error(f"artifacts[{index}].id must be a non-empty string")
        elif identifier in seen:
            findings.error(f"duplicate artifact id: {identifier}")
        else:
            seen.add(identifier)
        route = artifact.get("route")
        if not isinstance(route, str) or route not in routes:
            findings.error(f"artifacts[{index}].route must be one of supported_routes")
        modality = artifact.get("modality")
        if isinstance(modality, str) and modality in modalities:
            covered.add(modality)
        else:
            findings.error(f"artifacts[{index}].modality must be one of required_modalities")
        if isinstance(route, str) and isinstance(modality, str) and route in route_modalities:
            mapped = route_modalities.get(route)
            if isinstance(mapped, list) and modality not in mapped:
                findings.error(f"artifacts[{index}] modality must be mapped to its route in route_modalities.{route}")
            elif isinstance(mapped, list):
                covered_route_modalities.add((route, modality))
        status = artifact.get("status")
        if not isinstance(status, str) or not status.strip():
            findings.error(f"artifacts[{index}].status must be a non-empty string")
        for key in ("source", "preview"):
            value = artifact.get(key)
            path = inside_project(project, value, f"artifacts[{index}].{key}", findings)
            if path:
                if key == "source":
                    require_nonempty_file(path, f"artifact {identifier or index} source", findings)
                else:
                    require_rendered_preview(path, f"artifact {identifier or index} preview", findings)
        qa = artifact.get("qa")
        if not isinstance(qa, dict):
            findings.error(f"artifacts[{index}].qa must be an object with record and checks")
        else:
            qa_path = inside_project(project, qa.get("record"), f"artifacts[{index}].qa.record", findings)
            if qa_path:
                require_qa_record(qa_path, identifier or str(index), findings)
            checks = qa.get("checks")
            if not isinstance(checks, list) or not checks or not all(isinstance(item, str) and item.strip() for item in checks):
                findings.error(f"artifacts[{index}].qa.checks must be a non-empty list of completed checks")
        if release and status not in {"approved", "ready"}:
            findings.error(f"release artifact {identifier or index} must be approved or ready")
    if release:
        for modality in modalities:
            if modality not in covered:
                findings.error(f"release package has no artifact record for modality {modality!r}")
        for route in valid_routes:
            mapped = route_modalities.get(route)
            if not isinstance(mapped, list):
                continue
            for modality in mapped:
                if isinstance(modality, str) and (route, modality) not in covered_route_modalities:
                    findings.error(f"release package has no artifact record for route {route!r} and modality {modality!r}")
        if state != "ready":
            findings.error("release package state must be 'ready'")
    return valid_routes


def main() -> None:
    args = parse_args()
    findings = Findings()
    project = Path(args.project).expanduser().resolve()
    if not project.is_dir():
        findings.error(f"project directory does not exist: {project}")
        project = Path(args.project)
    system_path = inside_project(project, args.system_dir, "--system-dir", findings)
    entrypoint_path = inside_project(project, args.entrypoint, "--entrypoint", findings)
    if system_path == project:
        findings.error("--system-dir must name a project subdirectory")
    if system_path is None or entrypoint_path is None:
        system_path = project / SYSTEM_DIR
        entrypoint_path = project / ENTRYPOINT

    require_file(entrypoint_path, "root agent entrypoint", findings)
    if not system_path.is_dir():
        findings.error(f"missing system directory: {system_path}")
    else:
        for name in MODULES:
            require_file(system_path / name, f"core module {name}", findings)
        require_file(system_path / "README.md", "system README", findings)
        require_file(system_path / "qa" / "visual-preflight.md", "visual preflight", findings)
        require_file(system_path / "agent-harness" / "SKILL.md", "project-local meta skill", findings)
        require_file(system_path / "agent-harness" / "checks.md", "harness checks", findings)
        manifest_path = system_path / "MANIFEST.json"
        routes: list[str] = []
        if require_file(manifest_path, "MANIFEST.json", findings):
            manifest = load_manifest(manifest_path, findings)
            if manifest:
                routes = check_manifest(project, system_path, args.entrypoint, manifest, args.release, findings)
        for route in routes:
            require_file(system_path / "agent-harness" / "playbooks" / f"{route}.md", f"harness playbook {route}", findings)
        if entrypoint_path.is_file():
            entrypoint_text = entrypoint_path.read_text(encoding="utf-8")
            if "agent-harness/SKILL.md" not in entrypoint_text or "MANIFEST.json" not in entrypoint_text:
                findings.error("root agent entrypoint must route to the manifest and project-local harness")
            if args.release and not READY_ENTRYPOINT.search(entrypoint_text):
                findings.error("release root agent entrypoint must declare **State:** `ready`")
        if args.release:
            text_paths = [
                entrypoint_path,
                manifest_path,
                system_path / "README.md",
                system_path / "qa" / "visual-preflight.md",
                system_path / "agent-harness" / "SKILL.md",
                system_path / "agent-harness" / "checks.md",
            ]
            text_paths.extend(system_path / name for name in MODULES)
            text_paths.extend(system_path / "agent-harness" / "playbooks" / f"{route}.md" for route in routes)
            check_placeholders(project, text_paths, findings)

    for message in findings.warnings:
        print(f"WARNING: {message}")
    if findings.errors:
        for message in findings.errors:
            print(f"ERROR: {message}")
        raise SystemExit(1)
    level = "release" if args.release else "structural"
    print(f"PASS: {level} validation passed for {project}")


if __name__ == "__main__":
    main()
