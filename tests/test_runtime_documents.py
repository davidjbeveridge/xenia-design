import os, tempfile, unittest, zipfile
from pathlib import Path
from unittest import mock
import sys
sys.path.insert(0, str(Path(__file__).parents[1] / "skills/xenia-design-director"))
from runtime.documents import DocumentError, create_docx, render_docx, validate_document

SPEC = {"title": "Synthetic Smoke", "intro": "A bounded editable document.", "identity": {"font": "Aptos", "margin_inches": .7}, "sections": [{"type": "heading", "text": "Details"}, {"type": "paragraph", "text": "Body text."}, {"type": "table", "headers": ["A", "B"], "rows": [["1", "2"]]}, {"type": "citations", "items": ["Source one"]}]}

class DocumentTests(unittest.TestCase):
    def test_validation_and_editable_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = create_docx(SPEC, Path(tmp) / "out.docx")
            with zipfile.ZipFile(path) as archive:
                xml = archive.read("word/document.xml")
            self.assertIn(b"Body text", xml); self.assertIn(b"<w:tbl", xml)

    def test_invalid_path_and_missing_renderer_block(self):
        with self.assertRaises(DocumentError): validate_document({**SPEC, "sections": [{"type": "bad"}]})
        with tempfile.TemporaryDirectory() as tmp:
            path = create_docx(SPEC, Path(tmp) / "out.docx")
            manifest = render_docx(path, Path(tmp) / "render")
            self.assertEqual(manifest["render"]["status"], "blocked")

    def test_mac_tmp_alias_is_allowed_but_project_symlinks_are_rejected(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = Path(tmp)
            created = create_docx(SPEC, root / "out.docx", project_root=root)
            self.assertTrue(created.is_file())
            target = root / "target"; target.mkdir()
            os.symlink(target, root / "linked")
            with self.assertRaises(DocumentError):
                create_docx(SPEC, root / "linked" / "escaped.docx", project_root=root)
            with self.assertRaises(DocumentError):
                render_docx(created, root / "linked" / "render", renderer=["unused"])

    def test_figure_fits_page_and_preserves_source(self):
        try:
            from PIL import Image
            from docx import Document
        except ImportError:
            self.skipTest("Pillow or python-docx unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); image = root / "figure.png"
            Image.new("RGB", (2000, 1000), (20, 30, 40)).save(image)
            source = image.read_bytes()
            spec = {**SPEC, "sections": [{"type": "figure", "image": "figure.png", "caption": "Engineering figure."}]}
            created = create_docx(spec, root / "out.docx", project_root=root)
            document = Document(created); section = document.sections[0]
            self.assertEqual(len(document.inline_shapes), 1)
            self.assertLessEqual(document.inline_shapes[0].width, section.page_width - section.left_margin - section.right_margin)
            self.assertEqual(image.read_bytes(), source)

    def test_render_uses_fresh_destination_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = create_docx(SPEC, root / "source.docx")
            source_hash = source.read_bytes()
            def rendered(command, **kwargs):
                output = Path(command[command.index("--output_dir") + 1])
                (output / "proof.pdf").write_bytes(b"pdf")
                (output / "page-1.png").write_bytes(b"png")
                return type("Result", (), {"returncode": 0, "stdout": "rendered", "stderr": ""})()
            with mock.patch("runtime.documents.subprocess.run", side_effect=rendered):
                manifest = render_docx(source, root / "render", renderer=["renderer"])
            self.assertEqual(manifest["render"]["status"], "uninspected")
            self.assertEqual(source.read_bytes(), source_hash)
            self.assertTrue((root / "render" / "proof.pdf").is_file())
            self.assertFalse(list(root.glob("render-*")))
            with self.assertRaises(DocumentError):
                render_docx(source, root / "render", renderer=["renderer"])

if __name__ == "__main__": unittest.main()
