from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def run(*args: str, input_text: str | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [str(arg) for arg in args],
        cwd=ROOT,
        input=input_text,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if check and result.returncode != 0:
        raise AssertionError(
            f"command failed ({result.returncode}): {' '.join(map(str, args))}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


class SeedTests(unittest.TestCase):
    script = ROOT / "skills" / "xenia-creative-seeds" / "scripts" / "seedkit.py"

    def test_seedkit_is_reproducible(self) -> None:
        command = [PYTHON, self.script, "string", "--length", "48", "--seed", "stable-a", "--format", "json"]
        first = json.loads(run(*command).stdout)
        second = json.loads(run(*command).stdout)
        self.assertEqual(first, second)
        self.assertEqual(len(first["values"]), 48)

    def test_seedkit_can_generate_50_unique_generic_words(self) -> None:
        result = json.loads(
            run(PYTHON, self.script, "words", "--count", "50", "--bank", "all", "--unique", "--seed", "words-a", "--format", "json").stdout
        )
        self.assertEqual(len(result["values"]), 50)
        self.assertEqual(len(set(result["values"])), 50)


class NamespaceMigrationTests(unittest.TestCase):
    def test_xenia_manifest_has_alias_and_complete_dependency_closure(self) -> None:
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "xenia-design")
        self.assertEqual(manifest["version"], "3.1.0")
        self.assertEqual(manifest["primary_skill"], "xenia")
        self.assertIn("xenia", manifest["skills"])
        self.assertTrue(manifest["implicit_invocation"]["xenia"])
        self.assertEqual(manifest["dependencies"]["xenia"], ["xenia-design-director"])
        closure = set()
        pending = ["xenia"]
        while pending:
            name = pending.pop()
            if name in closure:
                continue
            closure.add(name)
            pending.extend(manifest["dependencies"].get(name, []))
        self.assertEqual(closure, set(manifest["skills"]))

    def test_xenia_alias_delegates_to_canonical_director(self) -> None:
        alias = (ROOT / "skills" / "xenia" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("../xenia-design-director/SKILL.md", alias)


class DirectionTests(unittest.TestCase):
    script = ROOT / "skills" / "xenia-direction-explorer" / "scripts" / "direction_matrix.py"

    def test_direction_matrix_is_reproducible_and_unique(self) -> None:
        command = [PYTHON, self.script, "--count", "8", "--seed", "direction-a", "--format", "json"]
        first = json.loads(run(*command).stdout)
        second = json.loads(run(*command).stdout)
        self.assertEqual(first, second)
        signatures = [tuple(item[axis] for axis in first["axis_order"]) for item in first["directions"]]
        self.assertEqual(len(signatures), len(set(signatures)))


class AmbitionTests(unittest.TestCase):
    script = ROOT / "skills" / "xenia-ambition-amplifier" / "scripts" / "entropy_packet.py"

    def test_entropy_packet_replays_and_accepts_ambition_record(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            record = Path(temp) / "record.json"
            packet = Path(temp) / "packet.json"
            record.write_text(json.dumps({"brief": {
                "ordinary_inputs": ["accordion", "weather vane", "bus transfer"],
                "mechanism_relationship_inputs": ["reversal", "threshold", "accumulation"],
            }}), encoding="utf-8")
            packet.write_text(run(PYTHON, self.script, "create", "--input", record, "--seed", "ambition-a", "--count", "4").stdout, encoding="utf-8")
            replay = json.loads(run(PYTHON, self.script, "replay", packet).stdout)
            self.assertTrue(replay["matches"])
            self.assertEqual(len(replay["sampled_inputs"]), 4)


class BriefTests(unittest.TestCase):
    script = ROOT / "skills" / "xenia-brief-forge" / "scripts" / "brief_tool.py"
    template = ROOT / "skills" / "xenia-brief-forge" / "assets" / "design-brief.template.json"

    def valid_brief(self) -> dict:
        data = json.loads(self.template.read_text(encoding="utf-8"))
        data["artifact"].update({
            "name": "Test surface",
            "surface": "web app",
            "platform": "responsive web",
            "scope": "greenfield",
            "required_states": ["default"],
        })
        data["product_truth"].update({
            "audience": "operators",
            "primary_job": "review exceptions",
            "required_content": ["exception list"],
            "prohibited_inventions": ["metrics", "customer claims"],
            "functional_requirements": ["filter exceptions"],
        })
        data["creative_direction"].update({
            "mode": "greenfield",
            "core_idea": "A quiet exception workbench",
            "emotional_target": ["calm", "precise"],
            "composition": "Open list with one persistent evidence rail",
            "typography": "Humanist sans for reading and tabular numerals for data",
            "color_strategy": "Neutral field with one red exception signal",
        })
        data["signature_moves"] = ["One evidence rail persists across selections"]
        data["anti_patterns"] = ["nested cards", "ambient animation", "vague status chips"]
        data["motion"]["reduced_motion"] = "State changes remain immediate without spatial interpolation"
        data["responsive_and_accessibility"]["viewports"] = ["1440x900", "390x844"]
        data["acceptance"]["rendered_states"] = ["default desktop", "default mobile"]
        data["acceptance"]["deterministic_checks"] = ["no horizontal overflow"]
        return data

    def test_valid_brief_passes_and_renders(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            brief = Path(temp) / "brief.json"
            rendered = Path(temp) / "brief.md"
            brief.write_text(json.dumps(self.valid_brief()), encoding="utf-8")
            validation = Path(temp) / "validation.json"
            result = run(PYTHON, self.script, "validate", brief, "--format", "json", "--out", validation)
            self.assertEqual(result.stdout, "")
            report = json.loads(validation.read_text(encoding="utf-8"))
            self.assertEqual(report["errors"], [])
            run(PYTHON, self.script, "render", brief, "--out", rendered)
            self.assertIn("# Design brief: Test surface", rendered.read_text(encoding="utf-8"))

    def test_showcase_brief_requires_a_complete_signature_experience(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            data = self.valid_brief()
            data["signature_experience"]["ambition_level"] = "showcase"
            brief = Path(temp) / "brief.json"
            brief.write_text(json.dumps(data), encoding="utf-8")
            report = json.loads(run(PYTHON, self.script, "validate", brief, "--format", "json", check=False).stdout)
            self.assertTrue(report["errors"])
            self.assertIn("experience_promise is required for a showcase signature_experience", report["errors"])

    def test_empty_template_fails(self) -> None:
        result = run(PYTHON, self.script, "validate", self.template, "--format", "json", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertGreater(len(json.loads(result.stdout)["errors"]), 0)


class AuditTests(unittest.TestCase):
    ai_script = ROOT / "skills" / "xenia-ai-tell-audit" / "scripts" / "scan_source.py"
    copy_script = ROOT / "skills" / "xenia-copy-polish" / "scripts" / "lint_copy.py"

    def test_ai_tell_scanner_finds_cross_layer_cluster(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "sample.html"
            source.write_text(
                """<!doctype html><style>
.hero { background: linear-gradient(90deg, #00f, #f0f); backdrop-filter: blur(18px); border-radius: 9999px; }
</style><h1>Unlock your powerful workflow</h1>""",
                encoding="utf-8",
            )
            report = json.loads(run(PYTHON, self.ai_script, temp, "--format", "json").stdout)
            ids = {item["id"] for item in report["signals"]}
            self.assertTrue({"gradient-declaration", "backdrop-blur", "extreme-radius"}.issubset(ids))
            self.assertIn("synthetic-saas-surface", {item["id"] for item in report["clusters"]})
            self.assertEqual(report["authorship_inference"], "not-performed")

    def test_copy_linter_flags_vague_copy_and_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "sample.html"
            source.write_text(
                "<h1>Unlock your powerful potential!!</h1><a href='/one'>Learn more</a><a href='/two'>Learn more</a>",
                encoding="utf-8",
            )
            report = json.loads(run(PYTHON, self.copy_script, source, "--format", "json").stdout)
            signals = report["summary"]["by_signal"]
            self.assertIn("generic-transformation-claim", signals)
            self.assertIn("weak-cta", signals)
            self.assertGreaterEqual(report["summary"]["duplicate_groups"], 1)

    def test_copy_linter_consumes_runtime_inventory_without_linting_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "copy.json"
            source.write_text(json.dumps({
                "kind": "web-runtime-copy-inventory",
                "url": "http://localhost:3000",
                "items": [
                    {"selector": "#hero", "kind": "text", "text": "The future of powerful workflows"},
                    {"selector": ".cta", "kind": "text", "text": "Get started"}
                ]
            }), encoding="utf-8")
            report = json.loads(run(PYTHON, self.copy_script, source, "--format", "json").stdout)
            self.assertEqual(report["summary"]["items"], 2)
            texts = {item["text"] for item in report["items"]}
            self.assertNotIn("http://localhost:3000", texts)
            self.assertIn("Get started", texts)


class RunbookTests(unittest.TestCase):
    script = ROOT / "skills" / "xenia-design-director" / "scripts" / "runbook.py"

    def test_runbook_initializes_all_techniques_and_requires_final_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            record = Path(temp) / "run.json"
            run(PYTHON, self.script, "init", "--scope", "greenfield", "--summary", "Design a dashboard", "--out", record)
            data = json.loads(record.read_text(encoding="utf-8"))
            self.assertEqual(len(data["techniques"]), 9)
            pending = run(PYTHON, self.script, "validate", record, "--final", "--format", "json", check=False)
            self.assertEqual(pending.returncode, 1)
            self.assertGreater(len(json.loads(pending.stdout)["errors"]), 0)

    def test_system_extension_suppresses_divergence_by_default(self) -> None:
        data = json.loads(run(PYTHON, self.script, "init", "--scope", "system-extension", "--summary", "Add settings").stdout)
        statuses = {item["id"]: item["status"] for item in data["techniques"]}
        self.assertEqual(statuses["external-entropy"], "skipped")
        self.assertEqual(statuses["ambitious-directions"], "skipped")


class CriticPacketTests(unittest.TestCase):
    script = ROOT / "skills" / "xenia-critic-loop" / "scripts" / "build_critic_packet.py"

    def test_packet_is_implementation_blind(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            brief = Path(temp) / "brief.json"
            brief.write_text(json.dumps({"artifact": {"name": "Test"}}), encoding="utf-8")
            packet = run(
                PYTHON,
                self.script,
                "--brief",
                brief,
                "--screenshot",
                "desktop.png",
                "--iteration",
                "2",
            ).stdout
            self.assertIn("iteration 2", packet)
            self.assertIn("Do not ask for source code", packet)
            self.assertIn("Return JSON only", packet)


class GateTests(unittest.TestCase):
    script = ROOT / "skills" / "xenia-production-gate" / "scripts" / "gate_tool.py"

    def write_inputs(self, directory: Path, failing: bool = False) -> dict[str, Path]:
        brief = directory / "brief.json"
        inspect = directory / "inspect.json"
        critic = directory / "critic.json"
        functional = directory / "functional.json"
        ai = directory / "ai.json"
        copy = directory / "copy.json"
        brief.write_text(json.dumps({"errors": [], "warnings": []}), encoding="utf-8")
        report = {
            "name": "desktop",
            "theme": "light",
            "document": {"horizontal_overflow_px": 20 if failing else 0},
            "counts": {
                "horizontal_overflow_elements": 1 if failing else 0,
                "clipped_text": 0,
                "missing_alt": 0,
                "unnamed_interactive": 0,
                "low_contrast_text": 0,
            },
            "evidence": {"horizontal_overflow_elements": [{"selector": ".bad"}] if failing else []},
        }
        inspect.write_text(json.dumps({"reports": [report]}), encoding="utf-8")
        critic.write_text(json.dumps({
            "overall_score": 8.0 if failing else 9.4,
            "top_gaps": [{"severity": "high", "gap": "broken hierarchy"}] if failing else [],
        }), encoding="utf-8")
        functional.write_text(json.dumps({"checks": [{"id": "primary", "status": "pass"}]}), encoding="utf-8")
        ai.write_text(json.dumps({"clusters": []}), encoding="utf-8")
        copy.write_text(json.dumps({"summary": {"findings": 0, "duplicate_groups": 0}}), encoding="utf-8")
        return {"brief": brief, "inspect": inspect, "critic": critic, "functional": functional, "ai": ai, "copy": copy}

    def command(self, inputs: dict[str, Path], json_out: Path) -> list[str | Path]:
        return [
            PYTHON,
            self.script,
            "--brief-validation",
            inputs["brief"],
            "--inspect",
            inputs["inspect"],
            "--critic",
            inputs["critic"],
            "--functional",
            inputs["functional"],
            "--ai-tells",
            inputs["ai"],
            "--copy-lint",
            inputs["copy"],
            "--json-out",
            json_out,
        ]

    def test_gate_passes_clean_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            inputs = self.write_inputs(directory)
            json_out = directory / "gate.json"
            run(*self.command(inputs, json_out))
            self.assertEqual(json.loads(json_out.read_text(encoding="utf-8"))["status"], "PASS")

    def test_gate_fails_overflow_and_severe_critic_gap(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            inputs = self.write_inputs(directory, failing=True)
            json_out = directory / "gate.json"
            result = run(*self.command(inputs, json_out), check=False)
            self.assertEqual(result.returncode, 1)
            report = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "FAIL")
            codes = {item["code"] for item in report["issues"]}
            self.assertIn("web.horizontal-overflow", codes)
            self.assertIn("critic.severe-gap", codes)

    def test_gate_requires_signature_proof_when_requested(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            inputs = self.write_inputs(directory)
            json_out = directory / "gate.json"
            result = run(*self.command(inputs, json_out), "--require-signature-proof", check=False)
            self.assertEqual(result.returncode, 1)
            report = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertIn("signature-proof.missing", {item["code"] for item in report["issues"]})


class PackagingTests(unittest.TestCase):
    def test_suite_validator_passes(self) -> None:
        result = run(PYTHON, ROOT / "validate_suite.py", "--json")
        report = json.loads(result.stdout)
        self.assertTrue(report["valid"])
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(report["summary"]["skills"], len(manifest["skills"]))

    def test_installer_expands_director_dependencies(self) -> None:
        result = run(PYTHON, ROOT / "install.py", "--target", "codex-repo", "--repo", "/tmp/example-project", "--skills", "xenia-design-director", "--dry-run")
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        # The director installs every specialist, but not the xenia entry-point alias.
        expected = [name for name in manifest["skills"] if name != manifest["primary_skill"]]
        selected = [line.split()[1] for line in result.stdout.splitlines() if line.startswith("COPY  ")]
        self.assertCountEqual(selected, expected)
        self.assertIn(f"skills selected: {len(expected)}\n", result.stdout)

    @unittest.skipUnless(shutil.which("node"), "Node is unavailable")
    def test_browser_scripts_expose_help_without_playwright(self) -> None:
        scripts = ROOT / "skills" / "xenia-web-proof" / "scripts"
        for name in ("capture.mjs", "inspect.mjs", "extract-copy.mjs"):
            with self.subTest(name=name):
                result = run("node", scripts / name, "--help")
                self.assertIn("Usage:", result.stdout)


if __name__ == "__main__":
    unittest.main()
