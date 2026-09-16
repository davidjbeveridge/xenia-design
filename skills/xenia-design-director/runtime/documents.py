"""Structured editable document authoring and explicit rendering adapter."""
from __future__ import annotations
import hashlib, json, math, subprocess, tempfile, os, shutil
from pathlib import Path
from typing import Any, Mapping, Sequence

class DocumentError(ValueError): pass

def _normalize_root_alias(path: str | Path) -> Path:
    """Normalize macOS system aliases without trusting project symlinks."""
    raw = Path(path).absolute()
    for alias in (Path("/tmp"), Path("/var")):
        try:
            relative = raw.relative_to(alias)
        except ValueError:
            continue
        target = alias.resolve()
        if target != alias:
            return target / relative
    return raw

def _reject_symlink_traversal(path: Path) -> None:
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise DocumentError("path must not traverse symlinks")

def _new_output_path(output: str | Path, project_root: str | Path | None = None) -> Path:
    candidate = _normalize_root_alias(output)
    if project_root is not None:
        root = _normalize_root_alias(project_root)
        _reject_symlink_traversal(root)
        root = root.resolve()
        if not candidate.is_relative_to(root):
            raise DocumentError("output escapes project root")
    _reject_symlink_traversal(candidate)
    if candidate.exists():
        raise DocumentError("output must be new")
    return candidate

def _safe(root: Path, name: str) -> Path:
    p = Path(name)
    if p.is_absolute() or ".." in p.parts: raise DocumentError("path must remain inside project")
    root = _normalize_root_alias(root)
    _reject_symlink_traversal(root)
    result = root / p
    _reject_symlink_traversal(result)
    result = result.resolve()
    if not result.is_relative_to(root.resolve()): raise DocumentError("path escapes project")
    return result

def validate_document(spec: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(spec, Mapping) or not isinstance(spec.get("title"), str) or not spec["title"].strip(): raise DocumentError("title is required")
    if not isinstance(spec.get("intro"), str) or not spec["intro"].strip(): raise DocumentError("intro is required")
    identity = spec.get("identity", {})
    if not isinstance(identity, Mapping): raise DocumentError("identity must be an object")
    margin, fontsize = identity.get("margin_inches", .75), identity.get("font_size", 10.5)
    if not isinstance(identity.get("font", "Aptos"), str) or not identity.get("font", "Aptos").strip() or isinstance(margin, bool) or not isinstance(margin, (int, float)) or not math.isfinite(margin) or margin <= 0 or isinstance(fontsize, bool) or not isinstance(fontsize, (int, float)) or not math.isfinite(fontsize) or fontsize <= 0: raise DocumentError("invalid identity font or margin")
    sections = spec.get("sections")
    if not isinstance(sections, list): raise DocumentError("sections must be an array")
    allowed = {"heading", "paragraph", "table", "figure", "pagebreak", "citations"}
    for section in sections:
        if not isinstance(section, Mapping) or section.get("type") not in allowed: raise DocumentError("invalid section type")
        kind = section["type"]
        if kind in {"heading", "paragraph"} and (not isinstance(section.get("text"), str) or not section["text"].strip()): raise DocumentError(f"{kind} requires text")
        if kind == "heading" and (isinstance(section.get("level", 1), bool) or not isinstance(section.get("level", 1), int) or not 1 <= section.get("level", 1) <= 9): raise DocumentError("invalid heading level")
        if kind == "figure" and (not isinstance(section.get("caption"), str) or not isinstance(section.get("image"), str) or Path(section["image"]).is_absolute()): raise DocumentError("figure requires relative image and caption")
        if kind == "table" and (not isinstance(section.get("headers"), list) or not isinstance(section.get("rows"), list) or not section["headers"] or not all(isinstance(x, str) for x in section["headers"]) or any(not isinstance(row, list) or len(row) != len(section["headers"]) for row in section["rows"])): raise DocumentError("invalid table")
        if kind == "citations" and (not isinstance(section.get("items", []), list) or not all(isinstance(x, str) for x in section.get("items", []))): raise DocumentError("citations must be strings")
    return {"title": spec["title"], "intro": spec["intro"], "identity": dict(identity), "sections": [dict(s) for s in sections]}

def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def create_docx(spec: Mapping[str, Any], output: str | Path, *, project_root: str | Path | None = None) -> Path:
    spec = validate_document(spec); output = _new_output_path(output, project_root)
    root = _normalize_root_alias(project_root).resolve() if project_root else output.parent
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        from docx import Document
        from docx.shared import Inches, Pt
    except ImportError as exc: raise DocumentError("python-docx capability missing") from exc
    doc = Document(); section = doc.sections[0]; margin = float(spec["identity"].get("margin_inches", .75)); section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(margin)
    style = doc.styles["Normal"]; style.font.name = spec["identity"].get("font", "Aptos"); style.font.size = Pt(float(spec["identity"].get("font_size", 10.5)))
    for stylename in ("Title", "Heading 1", "Heading 2", "Heading 3"):
        doc.styles[stylename].font.color.rgb = __import__("docx").shared.RGBColor(0, 0, 0)
        style_ppr = doc.styles[stylename]._element.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pPr")
        if style_ppr is not None:
            for border in list(style_ppr.findall("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pBdr")):
                style_ppr.remove(border)
    title_para = doc.add_heading(spec["title"], 0)
    for paragraph in [title_para] + [p for p in doc.paragraphs if p.style.name.startswith("Heading")]:
        ppr = paragraph._p.get_or_add_pPr()
        borders = ppr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pBdr")
        if borders is not None: ppr.remove(borders)
    doc.add_paragraph(spec["intro"])
    for item in spec["sections"]:
        kind = item["type"]
        if kind == "heading": doc.add_heading(item["text"], level=int(item.get("level", 1)))
        elif kind == "paragraph": doc.add_paragraph(item["text"])
        elif kind == "figure":
            image = _safe(root, item["image"])
            if not image.is_file(): raise DocumentError("figure image does not exist")
            doc.add_picture(str(image), width=section.page_width-section.left_margin-section.right_margin); doc.add_paragraph(item["caption"], style="Caption")
        elif kind == "pagebreak": doc.add_page_break()
        elif kind == "citations": doc.add_heading("Citations", level=1); [doc.add_paragraph(str(x)) for x in item.get("items", [])]
        elif kind == "table":
            table = doc.add_table(rows=1, cols=len(item["headers"])); table.rows[0]._tr.get_or_add_trPr().append(__import__("docx").oxml.OxmlElement("w:tblHeader"));
            for cell, value in zip(table.rows[0].cells, item["headers"]): cell.text = str(value)
            for row in item["rows"]:
                if not isinstance(row, Sequence) or len(row) != len(item["headers"]): raise DocumentError("table row width mismatch")
                cells = table.add_row().cells
                for cell, value in zip(cells, row): cell.text = str(value)
    fd, temporary = tempfile.mkstemp(prefix=".document-", suffix=".docx", dir=output.parent); os.close(fd)
    try:
        doc.save(temporary)
        try: os.link(temporary, output)
        except FileExistsError: raise DocumentError("output appeared during creation") from None
    finally:
        if os.path.exists(temporary): os.unlink(temporary)
    return output

def render_docx(source: str | Path, output_dir: str | Path, renderer: Sequence[str] | None = None) -> dict[str, Any]:
    source = _normalize_root_alias(source).resolve()
    output_dir = _new_output_path(output_dir)
    manifest = {"source": {"path": str(source), "sha256": _hash(source)}, "render": {"status": "blocked", "reason": "renderer capability missing"}, "artifacts": []}
    if not renderer: return manifest
    if any(not isinstance(x, str) or not x for x in renderer): raise DocumentError("renderer must be an explicit argv list")
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    fresh = Path(tempfile.mkdtemp(prefix="render-", dir=output_dir.parent))
    command = list(renderer) + [str(source), "--output_dir", str(fresh), "--emit_pdf"]
    try: completed = subprocess.run(command, check=False, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        shutil.rmtree(fresh, ignore_errors=True); manifest["render"] = {"status": "blocked", "reason": str(exc)}; return manifest
    if completed.returncode != 0:
        shutil.rmtree(fresh, ignore_errors=True); manifest["render"] = {"status": "blocked", "reason": completed.stderr[-2000:]}; return manifest
    files = sorted(p for p in fresh.iterdir() if p.suffix.lower() in {".pdf", ".png"})
    if not any(p.suffix.lower() == ".pdf" for p in files) or not any(p.suffix.lower() == ".png" for p in files):
        shutil.rmtree(fresh, ignore_errors=True); manifest["render"] = {"status": "blocked", "reason": "renderer produced no PDF and page PNG outputs"}; return manifest
    try:
        output_dir.mkdir(exist_ok=False)
        for p in files: shutil.copy2(p, output_dir / p.name)
    finally: shutil.rmtree(fresh, ignore_errors=True)
    files = sorted(p for p in output_dir.iterdir() if p.suffix.lower() in {".pdf", ".png"})
    manifest["render"] = {"status": "uninspected", "stdout": completed.stdout[-1000:]}
    manifest["artifacts"] = [{"path": str(p), "sha256": _hash(p), "inspection": "uninspected"} for p in files]
    return manifest
