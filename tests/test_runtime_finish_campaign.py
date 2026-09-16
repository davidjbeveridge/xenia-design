import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import sys


RUNTIME = Path(__file__).parents[1] / "skills" / "xenia-design-director"
sys.path.insert(0, str(RUNTIME))

from runtime.actions import register_default_actions
from runtime.campaign import create_campaign
from runtime.engine import Runtime
from runtime.evidence import register_evidence
from runtime.integration import finish


INTENT = {"schema_version": 1, "audience": "users", "outcome": "campaign", "ambition": "standard",
          "identity_fidelity": "strict", "experience_freedom": "constrained", "media": ["web", "slides"],
          "constraints": ["bounded"], "claims": [], "preferences": {}, "protected_strengths": [],
          "representation_constraints": {}}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CampaignFinishTests(unittest.TestCase):
    def setup_campaign(self, root):
        stage = {"schema_version": 1, "id": "build", "deps": [], "inputs": [], "execution_class": "deterministic",
                 "budget": {"max_active_seconds": 30, "max_attempts": 1}, "outputs": ["out.json"],
                 "checks": ["json-valid"], "status": "ready"}
        runtime = Runtime(root, "r1"); register_default_actions(runtime); runtime.init(INTENT, [stage])
        runtime.execute("build", "write-json", {"output": "out.json", "value": {"complete": True}})
        source = root / "source.txt"; source.write_text("owned source", encoding="utf-8")
        evidence = []; bindings = {}
        for index, medium in enumerate(("web", "slides")):
            artifact = root / f"{medium}.json"; artifact.write_text(json.dumps({"medium": medium}), encoding="utf-8")
            receipt = root / f"{medium}-receipt.json"
            receipt.write_text(json.dumps({"status": "passed", "artifact_hashes": {artifact.name: digest(artifact)}}), encoding="utf-8")
            item = register_evidence(root, source="source.txt", artifact=artifact.name, medium=medium,
                                     inspection_status="passed", verified=True)
            evidence.append(item)
            bindings[medium] = {"source_ids": ["source"], "artifact_paths": [artifact.name],
                                "adapter_receipt": {"path": receipt.name, "sha256": digest(receipt)},
                                "evidence_ids": [item["id"]], "message_index": index}
        campaign = create_campaign(
            {"name": "Fixture", "colors": {}, "type": {}, "assets": [{"id": "source", "hash": digest(source), "rights": "owned"}]},
            [{"id": "claim", "text": "Fixture claim", "source": "source", "status": "supported"}],
            [{"medium": medium, "audience": "users", "tension": "choice", "outcome": "clarity", "mechanism": "map", "cta": "Continue", "evidence_claim_ids": ["claim"]}
             for medium in ("web", "slides")],
            {medium: {"claim_ids": ["claim"]} for medium in ("web", "slides")})
        campaign_hash = hashlib.sha256(json.dumps(campaign, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
        package = {"schema_version": 1, "campaign": campaign,
                   "source_refs": [{"id": "source", "path": "source.txt", "sha256": digest(source), "rights": "owned"}],
                   "medium_bindings": bindings,
                   "semantic_review": {"campaign_hash": campaign_hash, "reviewer": "human", "status": "passed", "observations": ["fixture"]}}
        package_path = root / "campaign.json"; package_path.write_text(json.dumps(package), encoding="utf-8")
        return runtime, evidence

    def test_multi_medium_finish_cannot_bypass_campaign_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime, evidence = self.setup_campaign(Path(tmp))
            result = finish(runtime, evidence, required={"selected_media": ["web", "slides"]})
            self.assertEqual(result["artifact_status"], "blocked")
            self.assertIn("campaign_package", result["reason"])
            self.assertEqual(result["feedback_transport_status"], "required")

    def test_campaign_artifact_gate_stays_passed_when_feedback_transport_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); runtime, evidence = self.setup_campaign(root)
            reflection = root / "reflection.json"
            reflection.write_text(json.dumps({"version": 1, "session_key": "campaign-1", "summary": "done", "outcome": "done",
                                              "corrections": [], "operations": {}, "model_usage": {}, "next_experiment": "none"}), encoding="utf-8")
            class Failed:
                returncode = 2; stderr = "offline"; stdout = ""
            result = finish(runtime, evidence, required={"selected_media": ["web", "slides"], "campaign_package": "campaign.json"},
                            reflection_file="reflection.json", session_key="campaign-1", runner=lambda *args, **kwargs: Failed())
            self.assertEqual(result["artifact_status"], "passed")
            self.assertEqual(result["campaign_package"]["status"], "passed")
            self.assertEqual(result["feedback_transport_status"], "failed")
            self.assertEqual(result["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
