from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "xenia-production-gate" / "scripts" / "gate_tool.py"


class ExperienceGateTests(unittest.TestCase):
    def run_gate(self, review: Path | None = None, *extra: str) -> tuple[int, dict]:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "gate.json"
            command = [
                sys.executable, str(SCRIPT),
                "--no-require-brief", "--no-require-inspect", "--no-require-critic", "--no-require-functional",
                "--json-out", str(output),
            ]
            if review is not None:
                command += ["--experience-review", str(review)]
            command += list(extra)
            result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
            return result.returncode, json.loads(output.read_text(encoding="utf-8"))

    def review_file(self, directory: Path, **updates: object) -> Path:
        data: dict[str, object] = {
            "status": "pass",
            "composition_evidence": ["composition archive"],
            "craft_evidence": ["craft render"],
            "baseline_archive": "archive/baseline",
            "candidate_archive": "archive/candidate",
            "matching_context": True,
            "protected_quality_regressions": [],
            "rendered_evidence": ["renders/candidate.png"],
            "protected_qualities": [{"name": "identity", "status": "preserved", "evidence": ["renders/identity.png"]}],
            "temporal_required": False,
            "audio_required": False,
        }
        data.update(updates)
        path = directory / "experience-review.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    @staticmethod
    def codes(report: dict) -> set[str]:
        return {item["code"] for item in report["issues"]}

    def test_absent_review_fails_only_when_required(self) -> None:
        code, report = self.run_gate(None, "--require-experience-review")
        self.assertEqual(code, 1)
        self.assertIn("experience-review.missing", self.codes(report))
        code, report = self.run_gate(None)
        self.assertEqual(code, 0)
        self.assertNotIn("experience-review.missing", self.codes(report))

    def test_valid_review_passes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            review = self.review_file(Path(temp))
            code, report = self.run_gate(review, "--require-experience-review")
            self.assertEqual(code, 0)
            self.assertEqual(report["status"], "PASS")

    def test_required_temporal_and_audio_evidence_are_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            review = self.review_file(Path(temp), temporal_required=True, audio_required=True)
            code, report = self.run_gate(review)
            self.assertEqual(code, 1)
            self.assertIn("experience-review.temporal_evidence", self.codes(report))
            self.assertIn("experience-review.listening_evidence", self.codes(report))

    def test_regressions_fail_even_with_high_critic_score(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            review = self.review_file(directory, protected_quality_regressions=["contrast degraded"])
            critic = directory / "critic.json"
            critic.write_text(json.dumps({"overall_score": 9.9, "top_gaps": []}), encoding="utf-8")
            code, report = self.run_gate(review, "--critic", critic)
            self.assertEqual(code, 1)
            self.assertIn("experience-review.regressions", self.codes(report))

    def test_protected_quality_outcomes_block_required_review(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            missing = self.review_file(directory)
            data = json.loads(missing.read_text(encoding="utf-8"))
            del data["protected_qualities"]
            missing.write_text(json.dumps(data), encoding="utf-8")
            code, report = self.run_gate(missing, "--require-experience-review")
            self.assertEqual(code, 1)
            self.assertIn("experience-review.protected_qualities", self.codes(report))

            for outcome in ("unverified", "regressed"):
                review = self.review_file(directory, protected_qualities=[{"name": "identity", "status": outcome, "evidence": ["render"]}])
                code, report = self.run_gate(review, "--require-experience-review")
                self.assertEqual(code, 1)
                self.assertIn("experience-review.protected-quality", self.codes(report))

    def test_malformed_types_and_mismatched_context_fail(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            review = self.review_file(
                Path(temp),
                status=["pass"],
                composition_evidence="not-a-list",
                matching_context=False,
                temporal_required="yes",
                temporal_evidence=["", 3],
                listening_evidence=["", 4],
            )
            code, report = self.run_gate(review)
            self.assertEqual(code, 1)
            codes = self.codes(report)
            self.assertIn("experience-review.composition_evidence", codes)
            self.assertIn("experience-review.status", codes)
            self.assertIn("experience-review.mismatched", codes)
            self.assertIn("experience-review.temporal_required", codes)
            self.assertIn("experience-review.temporal_evidence", codes)
            self.assertIn("experience-review.listening_evidence", codes)


if __name__ == "__main__":
    unittest.main()
