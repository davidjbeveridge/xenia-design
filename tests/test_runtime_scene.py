import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parents[1] / "skills/xenia-design-director"))
from runtime.scene import SceneError, seek_scene, validate_scene, viewport_fit

def scene():
    return {"width": 100, "height": 50, "states": [{"id": "a", "objects": [{"id": "hero", "anchor": "hero", "x": 0, "y": 0}]}, {"id": "b", "objects": [{"id": "hero", "anchor": "hero", "x": 100, "y": 20}]}], "transitions": [{"from": "a", "to": "b"}]}

class SceneTests(unittest.TestCase):
    def test_bounds_duplicates_and_correspondence(self):
        self.assertEqual(validate_scene(scene())["width"], 100)
        with self.assertRaises(SceneError): validate_scene({**scene(), "width": 0})
        broken = scene(); broken["states"][1]["objects"] = []
        with self.assertRaises(SceneError): validate_scene(broken)
        duplicate = scene(); duplicate["states"][0]["objects"].append(duplicate["states"][0]["objects"][0])
        with self.assertRaises(SceneError): validate_scene(duplicate)

    def test_fit_seek_reverse_and_reduced_motion(self):
        self.assertEqual(viewport_fit(100, 50, 200, 200)["scale"], 2)
        forward = seek_scene(scene(), .25); reverse = seek_scene(scene(), .25)
        self.assertEqual(forward, reverse); self.assertEqual(forward["objects"][0]["x"], 25)
        self.assertEqual(seek_scene(scene(), .25, reduced_motion=True)["objects"][0]["x"], 0)

if __name__ == "__main__": unittest.main()
