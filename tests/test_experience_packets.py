import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(relative):
    spec = importlib.util.spec_from_file_location("packet_module", ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ExperiencePacketTests(unittest.TestCase):
    def test_playback_and_protected_quality_instructions(self):
        module = load("skills/xenia-critic-loop/scripts/build_critic_packet.py")
        packet = module.build_packet({}, {"dimensions": []}, [Path("still.png")], [], 1, [Path("motion.mp4")])
        self.assertIn("motion.mp4", packet)
        self.assertIn("preserved/regressed/unverified", packet)
        self.assertIn("simple concept may succeed", packet)
        no_media = module.build_packet({}, {"dimensions": []}, [], [], 1)
        self.assertIn("temporal and listening claims remain unverified", no_media)

    def test_brief_markdown_keeps_composition(self):
        module = load("skills/xenia-brief-forge/scripts/brief_tool.py")
        rendered = module.render_markdown({"experience_composition": {"score_path": "encounter.json"}})
        self.assertIn("encounter.json", rendered)
