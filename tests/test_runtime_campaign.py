import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "skills" / "xenia-design-director"))
from runtime.campaign import check_package, create_campaign, identity_hash, project_campaign, validate_campaign

class CampaignTests(unittest.TestCase):
    def base(self):
        identity={"name":"Field Notes","colors":{"ink":"#111"},"type":{"body":"sans"},"assets":[{"id":"mark","hash":"a"*64,"rights":"owned"}]}
        claims=[{"id":"c1","text":"A supported fact","source":"brief.md","status":"supported"}]
        messages=[{"audience":"makers","tension":"unclear","outcome":"decide","mechanism":"show evidence","evidence_claim_ids":["c1"],"cta":"Start"}]
        projections={"web":{"identity_hash":"x","claim_ids":["c1"]}}
        out=create_campaign(identity,claims,messages,projections)
        out["projections"]["web"]["identity_hash"]=identity_hash(out["identity"]); validate_campaign(out); return out
    def test_hash_projection_and_unknown(self):
        c=self.base(); c["future"]={"keep":True}; self.assertEqual(project_campaign(c,"web")["projection"]["identity_hash"],identity_hash(c["identity"]))
    def test_rejects_brand_claim_and_app_chrome(self):
        c=self.base(); c["identity"]["identity_hash"]="b"*64
        with self.assertRaises(ValueError): validate_campaign(c)
        c=self.base(); c["messages"][0]["app_chrome"]=True
        with self.assertRaises(ValueError): validate_campaign(c)
    def test_synthetic_disclosure_and_unverified_block(self):
        c=self.base(); c["claims"][0].update(status="synthetic");
        with self.assertRaises(ValueError): validate_campaign(c)
        c["messages"][0]["synthetic_disclosure"]=True; validate_campaign(c)
        c["claims"][0]["status"]="unverified"; self.assertEqual(check_package(c)["status"],"failed")
    def test_semantic_review_is_explicit(self):
        self.assertEqual(check_package(self.base())["semantic_review"],"blocked")

if __name__ == "__main__": unittest.main()
