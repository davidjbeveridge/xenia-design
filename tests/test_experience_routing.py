from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "xenia-design-director" / "scripts" / "runbook.py"


def init(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "init", *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


class ExperienceRoutingTests(unittest.TestCase):
    def record(self, *args: str) -> dict:
        result = init("--scope", "greenfield", "--summary", "Test", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_defaults_remain_conservative_and_record_task_axes(self) -> None:
        result = init("--scope", "system-extension", "--summary", "Add settings")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(
            data["task"]["ambition"], "standard"
        )
        self.assertEqual(data["task"]["experience_freedom"], "constrained")
        self.assertEqual(data["task"]["identity_fidelity"], "strict")
        self.assertNotIn("xenia-experience-lab", data["route"])
        statuses = {item["id"]: item["status"] for item in data["techniques"]}
        self.assertEqual(statuses["external-entropy"], "skipped")

    def test_extension_broad_showcase_reopens_creative_route(self) -> None:
        data = self.record(
            "--scope", "system-extension",
            "--ambition", "showcase",
            "--experience-freedom", "broad",
            "--identity-fidelity", "strict",
        )
        route = data["route"]
        self.assertEqual(route[0], "existing-system-extraction")
        self.assertIn("xenia-creative-seeds", route)
        self.assertIn("xenia-direction-explorer", route)
        self.assertIn("xenia-ambition-amplifier", route)
        self.assertIn("xenia-media-router", route)
        stages = ["xenia-experience-lab", "experience-composition", "xenia-brief-forge", "signature-prototype", "implementation", "rendered-proof"]
        self.assertEqual([route.index(stage) for stage in stages], sorted(route.index(stage) for stage in stages))
        statuses = {item["id"]: item["status"] for item in data["techniques"]}
        self.assertEqual(statuses["external-entropy"], "pending")

    def test_polish_broad_showcase_uses_complete_experience_route(self) -> None:
        result = init(
            "--scope", "polish", "--ambition", "showcase", "--experience-freedom", "broad"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        route = json.loads(result.stdout)["route"]
        stages = ["xenia-experience-lab", "experience-composition", "xenia-brief-forge", "signature-prototype", "implementation", "rendered-proof"]
        self.assertEqual([route.index(stage) for stage in stages], sorted(route.index(stage) for stage in stages))

    def test_lab_and_composition_precede_brief(self) -> None:
        data = self.record("--ambition", "frontier", "--experience-freedom", "broad")
        route = data["route"]
        self.assertLess(route.index("xenia-media-router"), route.index("xenia-experience-lab"))
        self.assertLess(route.index("xenia-experience-lab"), route.index("experience-composition"))
        self.assertLess(route.index("experience-composition"), route.index("xenia-brief-forge"))

    def test_focused_route_is_unchanged(self) -> None:
        result = init(
            "--scope", "focused-fix", "--summary", "Fix overflow",
            "--ambition", "frontier", "--experience-freedom", "broad",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["route"], ["focused-edit", "focused-render", "xenia-production-gate"])
        self.assertTrue(all(item["status"] == "not-applicable" for item in data["techniques"]))

    def test_invalid_axis_is_rejected(self) -> None:
        result = init("--ambition", "experimental")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid choice", result.stderr)

    def test_unhashable_axis_values_are_rejected(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("runbook", SCRIPT)
        assert spec and spec.loader
        runbook = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runbook)
        record = runbook.initialize("greenfield", "task", "summary")
        record["task"]["ambition"] = []
        result = runbook.validate(record, False)
        self.assertTrue(any(error.startswith("task.ambition") for error in result["errors"]))


if __name__ == "__main__":
    unittest.main()
