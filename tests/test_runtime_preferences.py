import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parents[1] / "skills" / "xenia-design-director"))
from runtime.preferences import (apply_edit, default_document, export_document,
    normalize_correction, reload_document, reset, resolve_correction, undo,
    validate_document)

class PreferenceTests(unittest.TestCase):
    def test_scope_isolation_unknown_roundtrip_and_undo(self):
        doc=default_document(); doc["future"]={"keep":True}
        doc=apply_edit(doc,scope="project",token="color",value={"primary":"#123"})
        doc=apply_edit(doc,scope="theme",token="motion",value={"duration":2})
        doc=undo(doc)
        self.assertIn("color",doc["scopes"]["project"]["tokens"]); self.assertEqual(doc["scopes"]["theme"]["tokens"],{})
        self.assertEqual(reload_document(export_document(doc))["future"],{"keep":True})

    def test_malformed_inputs_fail(self):
        with self.assertRaises(ValueError): apply_edit(default_document(),scope="bad",token="color",value=1)
        with self.assertRaises(ValueError): reload_document({"schema_version":2,"scopes":{}})
        with self.assertRaises(ValueError): normalize_correction({"target":"x"})

    def test_reset_and_correction_requires_matching_passed_evidence(self):
        doc=apply_edit(default_document(),scope="project",token="spacing",value={"unit":8}); doc=reset(doc,"project")
        self.assertEqual(doc["scopes"]["project"]["tokens"],{})
        correction={"target":"hero","state":"open","observation":"too dense","expected_result":"less dense","preference_or_requirement":"spacing","scope":"project","status":"open"}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/"src").mkdir(); (root/"out").mkdir(); (root/"src/a").write_text("a"); (root/"out/a.png").write_bytes(b"a")
            from runtime.evidence import register_evidence
            evidence=register_evidence(root,source="src/a",artifact="out/a.png",medium="web",inspection_status="passed")
            evidence.update(target="wrong",state="open")
            with self.assertRaises(ValueError): resolve_correction(correction,evidence,str(root))

if __name__ == "__main__": unittest.main()
