#!/usr/bin/env python3
"""Create and render synthetic document packets with LibreOffice and page PNG proof."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "xenia-design-director"))

from runtime.documents import create_docx, render_docx  # noqa: E402
from runtime.media import sha256  # noqa: E402

SOFFICE = Path("/Users/davidjbeveridge/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice")


def run(*args: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, capture_output=True, text=True, check=False, timeout=30)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "command failed")
    return result


def renderer_main(source: Path, output_dir: Path) -> int:
    if not SOFFICE.is_file():
        raise RuntimeError("bundled LibreOffice renderer is unavailable")
    pdftoppm = shutil.which("pdftoppm")
    if not pdftoppm:
        raise RuntimeError("pdftoppm is unavailable")
    with tempfile.TemporaryDirectory(prefix=".soffice-profile-", dir=output_dir.parent) as profile:
        run(str(SOFFICE), "--headless", f"-env:UserInstallation={Path(profile).as_uri()}", "--convert-to", "pdf", "--outdir", str(output_dir), str(source))
    pdf = output_dir / f"{source.stem}.pdf"
    if not pdf.is_file():
        raise RuntimeError("LibreOffice did not create a PDF")
    run(pdftoppm, "-png", "-r", "144", str(pdf), str(output_dir / "page"))
    return 0


def page_count(pdf: Path) -> int:
    pdfinfo = shutil.which("pdfinfo")
    if not pdfinfo:
        raise RuntimeError("pdfinfo is unavailable")
    result = run(pdfinfo, str(pdf))
    match = re.search(r"^Pages:\s+(\d+)$", result.stdout, re.MULTILINE)
    if not match:
        raise RuntimeError("pdfinfo did not report a page count")
    return int(match.group(1))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def render_packet(source: Path, destination: Path) -> tuple[dict, Path, list[Path]]:
    manifest = render_docx(source, destination, renderer=[sys.executable, str(Path(__file__).resolve()), "--renderer"])
    pdfs = [Path(item["path"]) for item in manifest["artifacts"] if item["path"].endswith(".pdf")]
    pngs = [Path(item["path"]) for item in manifest["artifacts"] if item["path"].endswith(".png")]
    require(len(pdfs) == 1 and pngs, "runtime renderer did not return one PDF and page PNGs")
    return manifest, pdfs[0], pngs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Retain proof in this directory")
    parser.add_argument("--renderer", action="store_true")
    parser.add_argument("source", nargs="?")
    parser.add_argument("--output_dir", type=Path)
    parser.add_argument("--emit_pdf", action="store_true")
    args = parser.parse_args()
    if args.renderer:
        if not args.source or not args.output_dir or not args.emit_pdf:
            raise SystemExit("renderer requires source, --output_dir, and --emit_pdf")
        return renderer_main(Path(args.source), args.output_dir)

    root = args.root.resolve() if args.root else Path(tempfile.mkdtemp(prefix="xenia-documents-smoke-"))
    root.mkdir(parents=True, exist_ok=True)
    from PIL import Image, ImageDraw
    figure = root / "engineering-figure.png"
    image = Image.new("RGB", (1200, 320), (20, 30, 42))
    drawing = ImageDraw.Draw(image)
    for x in range(0, 1200, 120):
        drawing.line((x, 0, x, 320), fill=(50, 90, 125), width=3)
    drawing.line((60, 260, 320, 180, 620, 205, 930, 105, 1140, 135), fill=(235, 190, 90), width=9)
    image.save(figure)
    figure_hash = sha256(figure)

    brief_dir = root / "brief"; brief_dir.mkdir()
    brief_source = create_docx({
        "title": "Synthetic Engineering Brief",
        "intro": "A bounded proof packet for a deterministic document path.",
        "identity": {"font": "Aptos", "margin_inches": .7, "font_size": 10.5},
        "sections": [
            {"type": "heading", "text": "Decision"},
            {"type": "paragraph", "text": "Verify the editable source and rendered output without changing the source artifact."},
            {"type": "table", "headers": ["Check", "Evidence"], "rows": [["Editable source", "DOCX package"], ["Rendered pages", "PDF and PNGs"]]},
        ],
    }, brief_dir / "brief.docx", project_root=brief_dir)
    brief_hash = sha256(brief_source)
    brief_manifest, brief_pdf, brief_pngs = render_packet(brief_source, brief_dir / "render")
    require(page_count(brief_pdf) == 1, "brief must render as exactly one page")
    require(len(brief_pngs) == 1, "brief must render exactly one page PNG")
    require(sha256(brief_source) == brief_hash, "brief DOCX changed while rendering")

    report_dir = root / "report"; report_dir.mkdir()
    report_source = create_docx({
        "title": "Synthetic Engineering Report",
        "intro": "Four deliberately separated pages exercise tables, figures, captions, citations, and page breaks.",
        "identity": {"font": "Aptos", "margin_inches": .7, "font_size": 10.5},
        "sections": [
            {"type": "heading", "text": "1. Verification surface"},
            {"type": "paragraph", "text": "This report is synthetic test content. It records execution evidence only."},
            {"type": "table", "headers": ["Artifact", "Expected result"], "rows": [["DOCX", "Editable"], ["PDF", "Four pages"], ["PNG", "One per page"]]},
            {"type": "pagebreak"},
            {"type": "heading", "text": "2. Figure fit"},
            {"type": "figure", "image": "engineering-figure.png", "caption": "Figure 1. Synthetic system trace for renderer verification."},
            {"type": "pagebreak"},
            {"type": "heading", "text": "3. Preservation"},
            {"type": "paragraph", "text": "The authoring source and figure remain hash-bound inputs while the renderer writes a fresh artifact directory."},
            {"type": "pagebreak"},
            {"type": "citations", "items": ["Synthetic engineering source A.", "Synthetic engineering source B."]},
        ],
    }, report_dir / "report.docx", project_root=root)
    report_hash = sha256(report_source)
    report_manifest, report_pdf, report_pngs = render_packet(report_source, report_dir / "render")
    require(page_count(report_pdf) == 4, "report must render as exactly four pages")
    require(len(report_pngs) == 4, "report must render exactly four page PNGs")
    require(sha256(report_source) == report_hash, "report DOCX changed while rendering")
    require(sha256(figure) == figure_hash, "figure source changed while creating or rendering the report")

    receipt = {
        "root": str(root),
        "brief": {"source": str(brief_source), "source_hash": brief_hash, "pdf": str(brief_pdf), "pages": 1, "pngs": [str(p) for p in brief_pngs], "manifest": brief_manifest},
        "report": {"source": str(report_source), "source_hash": report_hash, "figure": str(figure), "figure_hash": figure_hash, "pdf": str(report_pdf), "pages": 4, "pngs": [str(p) for p in report_pngs], "manifest": report_manifest},
    }
    receipt_path = root / "documents-smoke-receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True), encoding="utf-8")
    print(receipt_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
