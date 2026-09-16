"""Trusted deterministic registrations for the bounded medium adapters."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Mapping
from xml.etree import ElementTree

from .engine import Action, contained, file_hash


def _input(project: Path, stage: dict, name: str) -> Path:
    if not isinstance(name, str) or name not in stage["inputs"]:
        raise ValueError("adapter source must be a declared stage input")
    path = contained(project, name)
    if not path.is_file():
        raise ValueError(f"declared input does not exist: {name}")
    return path


def _output(project: Path, stage: dict, name: str) -> Path:
    if not isinstance(name, str) or name not in stage["outputs"]:
        raise ValueError("adapter output must be a declared stage output")
    path = contained(project, name)
    raw = project / name
    probe = raw
    while probe != project:
        if probe.is_symlink():
            raise ValueError("adapter output must not traverse a symlink")
        probe = probe.parent
    if path.exists():
        raise ValueError("adapter output must be new; overwrite is forbidden")
    if path == project / ".visual-design" or project / ".visual-design" in path.parents:
        raise ValueError("runtime state paths are reserved")
    return path


def _hash(path: Path) -> str:
    return file_hash(path)


def _json_input(project: Path, stage: dict, name: str) -> dict:
    path = _input(project, stage, name)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"adapter spec is invalid JSON: {name}") from exc
    if not isinstance(value, dict):
        raise ValueError("adapter spec must be a JSON object")
    return value


def _checks(stage: dict, allowed: set[str]) -> None:
    if any(check not in allowed for check in stage.get("checks", [])):
        raise ValueError("unsupported adapter check")


def _docx_editable(project: Path, path: Path, stage: dict) -> None:
    if path.suffix.lower() != ".docx" or not zipfile.is_zipfile(path):
        raise ValueError("DOCX output is not an editable OOXML package")
    with zipfile.ZipFile(path) as archive:
        if "word/document.xml" not in archive.namelist():
            raise ValueError("DOCX document.xml is missing")
        xml = archive.read("word/document.xml")
    root = ElementTree.fromstring(xml)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
          "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
    text = "".join(node.text or "" for node in root.findall(".//w:t", ns))
    spec = next((_json_input(project, stage, item) for item in stage["inputs"] if item.endswith(".json")), {})
    expected = spec.get("sections", [])
    tables = sum(section.get("type") == "table" for section in expected if isinstance(section, dict))
    images = sum(section.get("type") == "figure" for section in expected if isinstance(section, dict))
    with zipfile.ZipFile(path) as archive:
        actual_images = len([n for n in archive.namelist() if n.startswith("word/media/")])
    if spec.get("title") and spec["title"] not in text or spec.get("intro") and spec["intro"] not in text:
        raise ValueError("DOCX text does not match the declared spec")
    if len(root.findall(".//w:tbl", ns)) != tables or actual_images != images:
        raise ValueError("DOCX table/image counts do not match the declared spec")


def _media_hash_probe(project: Path, path: Path, stage: dict) -> None:
    from . import media
    if not path.is_file():
        raise ValueError("media output does not exist")
    output = path.relative_to(project.resolve()).as_posix()
    if Path(output).suffix.lower() not in media._AUDIO_EXT | media._VIDEO_EXT:
        raise ValueError("media output must be an audio or video stream")
    probe = media.inspect_media(project, output)
    duration = probe.get("probe", {}).get("format", {}).get("duration")
    if duration is None or float(duration) <= 0:
        raise ValueError("media output has no positive probed duration")
    file_hash(path)  # Runtime also records and verifies this hash in the receipt.


def _image_family_integrity(project: Path, path: Path, stage: dict) -> None:
    """Validate a declared, native image-family crop without trusting the recipe JSON."""
    from . import media
    recipe_name = next((item for item in stage["inputs"] if item.endswith(".json")), None)
    if recipe_name is None:
        raise ValueError("image-family check requires a declared recipe")
    recipe = media._validated_recipe(project, _json_input(project, stage, recipe_name))
    if recipe.get("transform") != "image_family":
        raise ValueError("image-family check received the wrong transform")
    expected = {name: item for name, item in recipe["outputs"].items()}
    relative = path.relative_to(project.resolve()).as_posix()
    names = [name for name, output in expected.items() if output == relative]
    if len(names) != 1 or not path.is_file():
        raise ValueError("image-family output is missing or undeclared")
    try:
        from PIL import Image
        with Image.open(path) as image:
            actual = image.size
    except Exception as exc:
        raise ValueError("image-family output is not a readable image") from exc
    target = recipe["params"]["crops"][names[0]]["size"]
    if list(actual) != target:
        raise ValueError("image-family output dimensions do not match its declared crop")


def _media_declared_paths(project: Path, stage: dict, recipe_name: str, recipe: Mapping[str, Any]) -> tuple[set[str], set[str]]:
    """Require recipe inputs and every output to be exactly stage-declared."""
    transform = recipe.get("transform")
    expected_inputs = {recipe_name}
    if transform == "image_family":
        expected_outputs = set(recipe.get("outputs", {}).values())
        expected_inputs.add(recipe.get("source"))
    elif transform == "video_encode_frames" and recipe.get("params", {}).get("frames"):
        expected_outputs = {recipe.get("output")}
        expected_inputs.update(item.get("path") for item in recipe["params"]["frames"] if isinstance(item, Mapping))
    else:
        expected_outputs = {recipe.get("output")}
        expected_inputs.add(recipe.get("source"))
    if None in expected_inputs or None in expected_outputs or set(stage["inputs"]) != expected_inputs or set(stage["outputs"]) != expected_outputs:
        raise ValueError("media recipe inputs and outputs must exactly match the declared stage")
    return expected_inputs, expected_outputs


def _docx_action(project: Path, parameters: dict, stage: dict, config: Mapping[str, Any]) -> dict:
    _checks(stage, {"docx-editable"})
    if not config.get("docx_capability"):
        raise ValueError("bundled python-docx capability must be explicitly configured")
    from . import documents
    spec_name = parameters.get("spec")
    spec = _json_input(project, stage, spec_name)
    for section in spec.get("sections", []):
        if isinstance(section, dict) and section.get("type") == "figure":
            _input(project, stage, section.get("image"))
    output_names = list(stage["outputs"])
    if len(output_names) != 1 or not output_names[0].lower().endswith(".docx"):
        raise ValueError("docx-create requires exactly one DOCX output")
    output = _output(project, stage, output_names[0]); output.parent.mkdir(parents=True, exist_ok=True)
    documents.create_docx(spec, output, project_root=project)
    return {"trusted_action": "docx-create", "output": output_names[0], "output_hash": _hash(output), "inspection": "uninspected"}


def _media_action(project: Path, parameters: dict, stage: dict, config: Mapping[str, Any]) -> dict:
    _checks(stage, {"media-hash-probe", "image-family-integrity"})
    from . import media
    recipe_name = parameters.get("recipe")
    recipe = _json_input(project, stage, recipe_name)
    if "argv" in recipe or not isinstance(recipe.get("transform"), str):
        raise ValueError("media recipe must be a typed recipe without argv")
    _media_declared_paths(project, stage, recipe_name, recipe)
    for name in stage["inputs"]:
        _input(project, stage, name)
    for name in stage["outputs"]:
        _output(project, stage, name)
    result = media.run_recipe(project, recipe)
    if recipe["transform"] == "image_family":
        hashes = {item["path"]: item["hash"] for item in result.get("outputs_manifest", [])}
        if set(hashes) != set(stage["outputs"]):
            raise ValueError("image-family output manifest does not match the declared stage")
        return {"trusted_action": "media-transform", "outputs": hashes, "inspection": "uninspected"}
    return {"trusted_action": "media-transform", "outputs": {recipe["output"]: result["output_hash"]}, "inspection": "uninspected"}


def _web_action(project: Path, parameters: dict, stage: dict, config: Mapping[str, Any]) -> dict:
    _checks(stage, {"web-proof-artifacts"})
    from . import web
    spec = parameters.get("spec")
    declaration = _json_input(project, stage, spec)
    allowed = {"entry", "dependencies", "viewports", "themes", "reduced_motion", "states"}
    if set(declaration) - allowed:
        raise ValueError("web proof spec contains unsupported fields")
    entry = declaration.get("entry")
    dependencies = declaration.get("dependencies", [])
    if not isinstance(dependencies, list) or not all(isinstance(item, str) for item in dependencies):
        raise ValueError("web dependencies must be an array of declared paths")
    _input(project, stage, entry)
    for dependency in dependencies:
        _input(project, stage, dependency)
    if set(dependencies) - set(stage["inputs"]):
        raise ValueError("web dependency is not a declared stage input")
    if not stage["outputs"]:
        raise ValueError("web-proof requires declared outputs")
    node = config.get("node_path") or config.get("node")
    node_modules_root = config.get("node_modules_root")
    viewports = declaration.get("viewports", web.VIEWPORTS)
    if not isinstance(viewports, list | tuple):
        raise ValueError("web viewports must be an array")
    themes = declaration.get("themes", ("light", "dark"))
    if not isinstance(themes, list | tuple):
        raise ValueError("web themes must be an array")
    reduced_motion = declaration.get("reduced_motion", "reduce")
    states = declaration.get("states")
    with tempfile.TemporaryDirectory(prefix="web-proof-") as temp:
        capture_dir = Path(temp) / "capture"
        result = web.capture_web_proof(project, entry, capture_dir, dependency_files=dependencies, node_path=node, node_modules_root=node_modules_root,
                                       viewports=[tuple(item) for item in viewports], themes=themes,
                                       reduced_motion=reduced_motion, states=states)
        generated = {path.relative_to(capture_dir).as_posix(): path for path in capture_dir.rglob("*") if path.is_file()}
        declared = {}
        for relative, source in generated.items():
            candidates = [name for name in stage["outputs"] if name == relative or name.endswith("/" + relative)]
            if len(candidates) != 1:
                raise ValueError("web capture artifact does not have exactly one declared output")
            declared[relative] = candidates[0]
        if set(declared) != set(generated) or len(declared) != len(stage["outputs"]):
            raise ValueError("web capture artifacts do not exactly match declared stage outputs")
        hashes = {}
        for relative, source in generated.items():
            target_name = declared[relative]
            target = _output(project, stage, target_name); target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target); hashes[target_name] = _hash(target)
        manifest_name = next((name for relative, name in declared.items() if relative == "adapter-manifest.json"), None)
        if manifest_name:
            manifest_path = contained(project, manifest_name)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["output_dir"] = str(Path(manifest_name).parent)
            manifest["artifacts"] = [{"path": name, "sha256": digest} for name, digest in sorted(hashes.items())]
            manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
            hashes[manifest_name] = _hash(manifest_path)
    return {"trusted_action": "web-proof", "outputs": hashes, "inspection": "uninspected", "source": entry,
            "manifest_identity": result.get("manifest")}


def _web_proof_artifacts(path: Path, stage: dict) -> None:
    if not path.is_file():
        raise ValueError("web proof artifact missing")
    if path.suffix.lower() == ".json":
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("web proof JSON artifact is invalid") from exc
        if not isinstance(value, dict):
            raise ValueError("web proof JSON artifact must be an object")


def _slides_ooxml(path: Path, stage: dict) -> None:
    if path.suffix.lower() != ".pptx":
        return
    if not zipfile.is_zipfile(path):
        raise ValueError("slide deck is not an editable OOXML package")
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        if "ppt/presentation.xml" not in names or not any(name.startswith("ppt/slides/charts/chart") and name.endswith(".xml") for name in names):
            raise ValueError("slide deck is missing its native presentation or chart XML")
        slide_xml = [archive.read(name) for name in names if name.startswith("ppt/slides/slide") and name.endswith(".xml")]
    if not any(b"<a:tbl" in xml for xml in slide_xml):
        raise ValueError("slide deck is missing a native editable table")


def _slides_receipt(path: Path, stage: dict) -> None:
    if path.name != "receipt.json":
        return
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("slides receipt is invalid JSON") from exc
    if not isinstance(receipt, dict) or not isinstance(receipt.get("renderer"), dict) or receipt["renderer"].get("name") != "@oai/artifact-tool":
        raise ValueError("slides receipt lacks trusted renderer metadata")
    if not isinstance(receipt.get("sourceRefs"), list) or not isinstance(receipt.get("sourceHashes"), list):
        raise ValueError("slides receipt lacks source metadata")


def _slides_action(project: Path, parameters: dict, stage: dict, config: Mapping[str, Any]) -> dict:
    _checks(stage, {"slides-ooxml", "slides-receipt"})
    spec_name = parameters.get("spec")
    spec = _json_input(project, stage, spec_name)
    slides = spec.get("slides")
    if not isinstance(slides, list):
        raise ValueError("slides spec requires a slides array")
    expected_inputs = {spec_name}
    for slide in slides:
        if isinstance(slide, Mapping) and slide.get("layout") == "image":
            image = slide.get("imagePath")
            if not isinstance(image, str):
                raise ValueError("image slide needs a project-relative imagePath")
            _input(project, stage, image)
            expected_inputs.add(image)
    if set(stage["inputs"]) != expected_inputs:
        raise ValueError("slides spec inputs must exactly match the declared stage")
    output_paths = [_output(project, stage, name) for name in stage["outputs"]]
    parents = {item.parent for item in output_paths}
    if len(parents) != 1:
        raise ValueError("slides outputs must share one new output directory")
    output_dir = next(iter(parents))
    if output_dir.exists():
        raise ValueError("slides output directory must be new")
    names = set(stage["outputs"])
    if sum(name.endswith(".pptx") for name in names) != 1 or sum(name.endswith("/receipt.json") for name in names) != 1 or sum(name.endswith(".png") for name in names) != 6:
        raise ValueError("slides stage requires one PPTX, one receipt, and six PNG outputs")
    node = config.get("node_path") or config.get("node")
    if not isinstance(node, str) or not Path(node).is_file():
        raise ValueError("slides-export requires a configured Node executable")
    node_modules_root = config.get("node_modules_root")
    if not isinstance(node_modules_root, str) or not (Path(node_modules_root) / "@oai" / "artifact-tool" / "package.json").is_file():
        raise ValueError("slides-export requires @oai/artifact-tool in configured node_modules_root")
    runtime_dir = Path(__file__).resolve().parent
    driver = runtime_dir / "adapters" / "slides-cli.mjs"
    command = [node, str(driver), str(_input(project, stage, spec_name)), str(output_dir), str(project)]
    try:
        environment = os.environ.copy(); environment.pop("NODE_PATH", None); environment["XENIA_NODE_MODULES_ROOT"] = str(Path(node_modules_root).resolve())
        completed = subprocess.run(command, cwd=project, capture_output=True, text=True, check=False, timeout=120, env=environment)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("slides driver did not complete") from exc
    if completed.returncode != 0:
        raise ValueError("slides driver failed")
    try:
        result = json.loads((output_dir / "receipt.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("slides driver did not write valid receipt metadata") from exc
    if not isinstance(result, Mapping) or not isinstance(result.get("renderer"), Mapping):
        raise ValueError("slides driver lacks renderer metadata")
    if result["renderer"].get("name") != "@oai/artifact-tool" or result["renderer"].get("format") != "pptx":
        raise ValueError("slides driver renderer metadata is not trusted")
    actual = {path.relative_to(project.resolve()).as_posix() for path in output_dir.rglob("*") if path.is_file()}
    declared = set(stage["outputs"])
    if actual != declared:
        raise ValueError("slides driver artifacts do not exactly match declared stage outputs")
    artifacts = result.get("artifacts")
    if not isinstance(artifacts, list) or not all(isinstance(item, str) for item in artifacts):
        raise ValueError("slides driver returned malformed artifact metadata")
    driver_artifacts = {Path(item).resolve().relative_to(project.resolve()).as_posix() for item in artifacts}
    if driver_artifacts != declared - {next(name for name in declared if name.endswith("/receipt.json"))}:
        raise ValueError("slides driver returned undeclared artifacts")
    hashes = {name: _hash(contained(project, name)) for name in stage["outputs"]}
    reported_hashes = result.get("outputHashes")
    if not isinstance(reported_hashes, Mapping):
        raise ValueError("slides driver lacks output hash metadata")
    for relative, digest in reported_hashes.items():
        output_name = output_dir.relative_to(project).as_posix() + "/" + str(relative)
        if output_name not in hashes or not isinstance(digest, str) or hashes[output_name] != digest:
            raise ValueError("slides driver output hash metadata does not match artifacts")
    source_hashes = result.get("sourceHashes")
    if not isinstance(source_hashes, list) or any(not isinstance(item, Mapping) or not isinstance(item.get("path"), str) or not isinstance(item.get("sha256"), str) or len(item["sha256"]) != 64 for item in source_hashes):
        raise ValueError("slides driver source hash metadata is malformed")
    return {"trusted_action": "slides-export", "outputs": hashes, "inspection": "uninspected",
            "renderer": dict(result["renderer"]), "source_refs": result.get("sourceRefs", []),
            "source_hashes": result.get("sourceHashes", [])}


def register_adapter_actions(runtime, config: Mapping[str, Any] | None = None,
                             *, provenance: Mapping[str, Any] | None = None) -> None:
    config = dict(config or {})
    if provenance is None:
        from .actions import adapter_capabilities
        provenance = adapter_capabilities(config)
    common = {"config": config, "capabilities": dict(provenance or {})}
    runtime_dir = Path(__file__).resolve().parent
    skills_root = runtime_dir.parents[1]
    runtime.register(Action("docx-create", lambda p, x, s: _docx_action(p, x, s, config), revision="docx-create-v1",
                            closure=(Path(__file__), runtime_dir / "documents.py"), provenance=common))
    runtime.register(Action("media-transform", lambda p, x, s: _media_action(p, x, s, config), revision="media-transform-v1",
                            closure=(Path(__file__), runtime_dir / "media.py"), provenance=common))
    runtime.register(Action("slides-export", lambda p, x, s: _slides_action(p, x, s, config), revision="slides-export-v1",
                            closure=(Path(__file__), runtime_dir / "adapters" / "slides.mjs", runtime_dir / "adapters" / "slides-cli.mjs"), provenance=common))
    runtime.register(Action("web-proof", lambda p, x, s: _web_action(p, x, s, config), revision="web-proof-v1",
                            closure=(Path(__file__), runtime_dir / "web.py", skills_root / "xenia-web-proof" / "scripts" / "capture.mjs",
                                     skills_root / "xenia-web-proof" / "scripts" / "inspect.mjs"), provenance=common))
    runtime.register_check("docx-editable", lambda path, stage: _docx_editable(runtime.project, path, stage))
    runtime.register_check("media-hash-probe", lambda path, stage: _media_hash_probe(runtime.project, path, stage))
    runtime.register_check("image-family-integrity", lambda path, stage: _image_family_integrity(runtime.project, path, stage))
    runtime.register_check("slides-ooxml", _slides_ooxml)
    runtime.register_check("slides-receipt", _slides_receipt)
    runtime.register_check("web-proof-artifacts", _web_proof_artifacts)
