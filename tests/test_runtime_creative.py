import json, tempfile, unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parents[1]/"skills/xenia-design-director"))
from runtime.creative import creative_search, load_corpus, stop_reason, transform_request, retrieve_mechanisms
from runtime.contracts import canonical_hash

class CreativeTests(unittest.TestCase):
 def test_corpus_all_media_and_owned(self):
  rows=load_corpus(Path(__file__).parents[1]/"skills/xenia-design-director/runtime/assets/mechanisms.json")
  self.assertEqual(len(rows),18); self.assertEqual({r["medium"] for r in rows},{"web","slides","documents","images","video","audio"})
 def test_owned_recipe_retrieval_is_scoped_and_replayable(self):
  found=retrieve_mechanisms("reveal layers",medium="web")
  self.assertTrue(found); self.assertTrue(all(row["medium"]=="web" and row["rights"]=="owned" for row in found))
  self.assertEqual(found,retrieve_mechanisms("reveal layers",medium="web"))
  self.assertEqual(len(found[0]["reference_hash"]),64)
  self.assertEqual(retrieve_mechanisms("nonexistentzzzz",medium="web"),[])
 def test_seed_replay_bounded_selection(self):
  axes={"topology":["linear","radial"],"temporal_structure":["staged","continuous"],"focal_hierarchy":["single","distributed"],"interaction":["hover","scroll"],"representation":["literal","abstract"]}
  a=creative_search(axes,seed=42,media="web"); b=creative_search(axes,seed=42,media="web")
  self.assertEqual(a,b); self.assertLessEqual(len(a["selected"]),6); self.assertEqual(len(a["render_requests"]),3)
 def test_transform_lineage_and_forbidden_operation(self):
  with self.assertRaisesRegex(ValueError,"forbidden"): transform_request({"topology":"linear"},operation="scale-inversion",seed=1,changed_axes=["topology"],protected_strengths=["identity"],medium="web",intent={"representation_constraints":{"forbidden_shortcuts":["scale-inversion"]}})
  out=transform_request({"topology":"linear"},operation="reorder-sequence",seed=1,changed_axes=["topology"],protected_strengths=["identity"],medium="web")
  self.assertEqual(len(out["parent_hash"]),64); self.assertEqual(out["request"]["aesthetic_claims"],[])
  self.assertEqual(out["request"]["source_values"],{"topology":"linear"})
  with self.assertRaisesRegex(ValueError,"protected axes"): transform_request({"topology":"linear"},operation="reorder-sequence",seed=1,changed_axes=["topology"],protected_strengths=["topology"],medium="web")
  with self.assertRaisesRegex(ValueError,"exist in parent"): transform_request({"x":1},operation="reorder-sequence",seed=1,changed_axes=["topology"],protected_strengths=[],medium="web")
  with self.assertRaisesRegex(ValueError,"for medium"): transform_request({"topology":"linear"},operation="reorder-sequence",seed=1,changed_axes=["topology"],protected_strengths=[],medium="images")
 def test_stop_has_real_critic_reason(self):
  critic={"schema_version":1,"id":"c1","target_hash":"a"*64,"round":1,"evidence":[{"kind":"render","artifact_hash":"b"*64,"inspection_status":"passed"}],"decision":"revise","inspection_status":"passed"}
  self.assertIn("maximum",stop_reason(critic,round=2)); self.assertIn("measured",stop_reason(critic,round=1))
  with self.assertRaises(ValueError): stop_reason({"improved":False},round=1)

if __name__ == "__main__": unittest.main()
