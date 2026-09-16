import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/xenia-design-director"))
from runtime.campaign import create_campaign, identity_hash
from runtime.campaign_package import verify_campaign_package
from runtime.evidence import register_evidence


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def campaign(source_hash):
    identity = {"name": "Synthetic", "colors": {}, "type": {}, "assets": [{"id": "logo", "hash": source_hash, "rights": "owned"}]}
    claims = [{"id": "claim", "text": "Synthetic relation", "source": "src", "status": "synthetic"}]
    messages = [{"medium": m, "audience": "users", "tension": "choice", "outcome": "clarity", "mechanism": "map", "cta": "Continue", "evidence_claim_ids": ["claim"], "synthetic_disclosure": True} for m in ("web", "slides")]
    projections = {m: {"claim_ids": ["claim"]} for m in ("web", "slides")}
    return create_campaign(identity, claims, messages, projections)


class CampaignPackageTests(unittest.TestCase):
    def make_package(self, root):
        source = root / "source.txt"; source.write_text("owned source")
        for medium in ("web", "slides"):
            artifact = root / f"{medium}.json"; artifact.write_text(json.dumps({"medium": medium}))
            receipt = root / f"{medium}-receipt.json"; receipt.write_text(json.dumps({"status": "passed", "artifact_hashes": {artifact.name: digest(artifact)}}))
        camp = campaign(digest(source)); refs = [{"id": "src", "path": "source.txt", "sha256": digest(source), "rights": "owned"}]
        evidence = [register_evidence(root, source="source.txt", artifact=f"{m}.json", medium=m, inspection_status="passed", verified=True) for m in ("web", "slides")]
        bindings = {}
        for i, m in enumerate(("web", "slides")):
            receipt = root / f"{m}-receipt.json"
            bindings[m] = {"source_ids": ["src"], "artifact_paths": [f"{m}.json"], "adapter_receipt": {"path": receipt.name, "sha256": digest(receipt)}, "evidence_ids": [evidence[i]["id"]], "message_index": i}
        package = {"schema_version": 1, "campaign": camp, "source_refs": refs, "medium_bindings": bindings, "semantic_review": {"campaign_hash": hashlib.sha256(json.dumps(camp, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest(), "reviewer": "human", "status": "passed", "observations": ["synthetic smoke"]}}
        return package, evidence

    def test_valid_two_medium_package_and_full_selected_media_requirement(self):
        with tempfile.TemporaryDirectory() as tmp:
            package, evidence = self.make_package(Path(tmp))
            result = verify_campaign_package(tmp, package, evidence, ["web", "slides"])
            self.assertEqual(result["status"], "passed")
            self.assertEqual(verify_campaign_package(tmp, package, evidence, ["web", "slides", "audio"])["status"], "failed")

    def test_valid_full_six_medium_package_with_temporal_and_listening_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); package, evidence = self.make_package(root); camp = package["campaign"]
            all_media = ["web", "slides", "documents", "images", "video", "audio"]
            for index, medium in enumerate(all_media[2:], 2):
                artifact = root / f"{medium}.json"; artifact.write_text(json.dumps({"medium": medium}))
                receipt = root / f"{medium}-receipt.json"; receipt.write_text(json.dumps({"status": "passed", "artifact_hashes": {artifact.name: digest(artifact)}}))
                kind = "temporal" if medium == "video" else ("listening" if medium == "audio" else "render")
                evidence.append(register_evidence(root, source="source.txt", artifact=artifact.name, medium=medium, kind=kind, inspection_status="passed", verified=True))
                camp["messages"].append({"medium": medium, "audience": "users", "tension": "choice", "outcome": "clarity", "mechanism": "map", "cta": "Continue", "evidence_claim_ids": ["claim"], "synthetic_disclosure": True})
                camp["projections"][medium] = {"claim_ids": ["claim"], "identity_hash": identity_hash(camp["identity"])}
                package["medium_bindings"][medium] = {"source_ids": ["src"], "artifact_paths": [artifact.name], "adapter_receipt": {"path": receipt.name, "sha256": digest(receipt)}, "evidence_ids": [evidence[-1]["id"]], "message_index": index}
            package["semantic_review"]["campaign_hash"] = hashlib.sha256(json.dumps(camp, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
            self.assertEqual(verify_campaign_package(root, package, evidence, all_media)["status"], "passed")

    def test_stale_identity_source_receipt_unknown_rights_and_review_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); package, evidence = self.make_package(root)
            package["source_refs"][0]["rights"] = "unknown"
            package["semantic_review"]["status"] = "uninspected"
            package["medium_bindings"]["web"]["artifact_paths"] = ["missing.json"]
            result = verify_campaign_package(root, package, evidence, ["web", "slides"])
            self.assertEqual(result["status"], "failed")
            package, evidence = self.make_package(root)
            root.joinpath("source.txt").write_text("mutated source")
            self.assertEqual(verify_campaign_package(root, package, evidence, ["web", "slides"])["status"], "failed")
            package, evidence = self.make_package(root)
            root.joinpath("web.json").write_text("mutated artifact")
            self.assertEqual(verify_campaign_package(root, package, evidence, ["web", "slides"])["status"], "failed")
            package, evidence = self.make_package(root)
            root.joinpath("web-receipt.json").write_text("{}")
            self.assertEqual(verify_campaign_package(root, package, evidence, ["web", "slides"])["status"], "failed")
            changed = copy.deepcopy(package); changed["campaign"]["identity"]["name"] = "changed"
            self.assertEqual(verify_campaign_package(root, changed, evidence, ["web", "slides"])["status"], "failed")

    def test_malformed_nested_declarations_fail_with_schema_reason_without_throwing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); package, evidence = self.make_package(root)
            cases = {
                "rights-list": lambda p, e: p["source_refs"][0].update(rights=[]),
                "evidence-object-id": lambda p, e: p["medium_bindings"]["web"].update(evidence_ids=[{}]),
                "source-ids-none": lambda p, e: p["medium_bindings"]["web"].update(source_ids=None),
                "artifact-paths-none": lambda p, e: p["medium_bindings"]["web"].update(artifact_paths=None),
                "review-status-list": lambda p, e: p["semantic_review"].update(status=[]),
                "tuple-evidence": lambda p, e: e.append(("not", "json")),
                "nonstring-key": lambda p, e: p.update({1: "not-json"}),
            }
            for name, mutate in cases.items():
                with self.subTest(name=name):
                    changed, changed_evidence = copy.deepcopy(package), copy.deepcopy(evidence)
                    mutate(changed, changed_evidence)
                    result = verify_campaign_package(root, changed, changed_evidence, ["web", "slides"])
                    self.assertEqual(result["status"], "failed")
                    self.assertTrue(result["gaps"][0].startswith("schema:"))

    def test_bound_file_mutations_and_evidence_symlink_alias_fail_independently(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for target in ("source.txt", "web.json", "web-receipt.json"):
                with self.subTest(target=target):
                    package, evidence = self.make_package(root)
                    root.joinpath(target).write_text("mutated", encoding="utf-8")
                    self.assertEqual(verify_campaign_package(root, package, evidence, ["web", "slides"])["status"], "failed")
            package, evidence = self.make_package(root)
            alias = root / "source-alias.txt"
            alias.symlink_to(root / "source.txt")
            evidence[0]["source"] = alias.name
            self.assertEqual(verify_campaign_package(root, package, evidence, ["web", "slides"])["status"], "failed")

    def test_receipt_metadata_and_multiple_bound_evidence_records_are_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); package, evidence = self.make_package(root)
            extra = root / "extra.json"; extra.write_text("{}", encoding="utf-8")
            receipt = root / "web-receipt.json"
            receipt.write_text(json.dumps({"status": "passed", "artifact_hashes": {"web.json": digest(root / "web.json"), "extra.json": digest(extra)}}), encoding="utf-8")
            package["medium_bindings"]["web"]["adapter_receipt"]["sha256"] = digest(receipt)
            self.assertEqual(verify_campaign_package(root, package, evidence, ["web", "slides"])["status"], "passed")
            package, evidence = self.make_package(root)
            additional = copy.deepcopy(evidence[0]); additional["id"] = "additional-web-proof"; additional["kind"] = "temporal"
            evidence.append(additional)
            package["medium_bindings"]["web"]["evidence_ids"].append(additional["id"])
            self.assertEqual(verify_campaign_package(root, package, evidence, ["web", "slides"])["status"], "passed")


if __name__ == "__main__": unittest.main()
