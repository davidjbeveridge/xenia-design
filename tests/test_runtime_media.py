import os, tempfile, unittest
from unittest import mock
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parents[1]/"skills/xenia-design-director"))
from runtime.media import audio_recipe, image_family_recipe, inspect_media, provider_request, run_recipe, sha256, video_frames_recipe

class MediaTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); (self.root/"in").mkdir(); (self.root/"out").mkdir(); (self.root/"in/a.wav").write_bytes(b"audio")
 def tearDown(self): self.tmp.cleanup()
 def test_fixed_recipe_and_stale_output(self):
  m=audio_recipe(self.root,"in/a.wav","out/a.wav",{"status":"owned"},duration=15,fade_out=1)
  self.assertNotIn("argv",m); (self.root/"in/a.wav").write_bytes(b"changed")
  with self.assertRaises(ValueError): run_recipe(self.root,m)
 def test_paths_missing_tool_and_uninspected(self):
  with self.assertRaises(ValueError): audio_recipe(self.root,"../x","out/a.wav",{"status":"owned"})
  self.assertEqual(provider_request("music","host.service")["generation_authorized"],False)
 def test_runner_atomic_output_and_no_inspection_claim(self):
  m=audio_recipe(self.root,"in/a.wav","out/a.wav",{"status":"owned"},duration=1)
  def runner(argv,**kwargs): Path(argv[-1]).write_bytes(b"out"); return type("R",(),{"returncode":0,"stderr":""})()
  result=run_recipe(self.root,m,runner=runner); self.assertEqual(result["inspection"],"uninspected"); self.assertTrue((self.root/"out/a.wav").exists())
 def test_competing_output_is_not_overwritten(self):
  m=audio_recipe(self.root,"in/a.wav","out/a.wav",{"status":"owned"},duration=1)
  def runner(argv,**kwargs):
   Path(argv[-1]).write_bytes(b"generated"); (self.root/"out/a.wav").write_bytes(b"competitor"); return type("R",(),{"returncode":0,"stderr":""})()
  with self.assertRaises(ValueError): run_recipe(self.root,m,runner=runner)
  self.assertEqual((self.root/"out/a.wav").read_bytes(),b"competitor")
 def test_output_parent_symlinks_are_rejected(self):
  os.symlink(self.root/"out",self.root/"linked")
  with self.assertRaises(ValueError): audio_recipe(self.root,"in/a.wav","linked/a.wav",{"status":"owned"},duration=1)
 def test_raw_recipe_cannot_bypass_execution_caps(self):
  audio=audio_recipe(self.root,"in/a.wav","out/a.wav",{"status":"owned"},duration=1)
  audio["params"]["duration"]=61
  with self.assertRaises(ValueError): run_recipe(self.root,audio)
  (self.root/"in/1.png").write_bytes(b"1")
  frames=video_frames_recipe(self.root,["in/1.png"],"out/a.mp4",{"status":"owned"},fps=24,duration=1)
  frames["params"]["frames"]=[{"path":"in/1.png","sha256":sha256(self.root/"in/1.png")}] * 301
  with self.assertRaises(ValueError): run_recipe(self.root,frames)
 def test_frame_staging_creates_missing_output_parent(self):
  (self.root/"in/1.png").write_bytes(b"one"); (self.root/"in/2.png").write_bytes(b"two")
  recipe=video_frames_recipe(self.root,["in/1.png","in/2.png"],"nested/out/a.mp4",{"status":"owned"},fps=24,duration=1)
  def runner(argv,**kwargs): Path(argv[-1]).write_bytes(b"video"); return type("R",(),{"returncode":0,"stderr":""})()
  run_recipe(self.root,recipe,runner=runner)
  self.assertTrue((self.root/"nested/out/a.mp4").is_file())
 def test_probe_missing_tool_fail_closed(self):
  with mock.patch("runtime.media.shutil.which",return_value=None):
   with self.assertRaises(FileNotFoundError): inspect_media(self.root,"in/a.wav")
 def test_image_family_preserves_source_and_dimensions(self):
  try:
   from PIL import Image
  except ImportError: self.skipTest("Pillow unavailable")
  source=self.root/"in/source.png"; Image.new("RGB",(100,60),(20,30,40)).save(source)
  source_hash=sha256(source)
  with self.assertRaisesRegex(ValueError,"two to sixteen"):
   image_family_recipe(self.root,"in/source.png",{"wide":"out/wide.png"},{"status":"owned"},crops={"wide":{"size":[80,40]}})
  recipe=image_family_recipe(self.root,"in/source.png",{"wide":"out/wide.png","square":"out/square.png"},{"status":"owned"},crops={"wide":{"size":[80,40],"focal":[.5,.5]},"square":{"size":[32,32],"focal":[.2,.8]}})
  result=run_recipe(self.root,recipe)
  with Image.open(self.root/"out/wide.png") as wide, Image.open(self.root/"out/square.png") as square:
   self.assertEqual(wide.size,(80,40)); self.assertEqual(square.size,(32,32))
  self.assertEqual(sha256(source),source_hash); self.assertEqual(len(result["outputs_manifest"]),2)
 def test_ordered_frames_carry_hashes_and_reject_bad_frame(self):
  (self.root/"in/1.png").write_bytes(b"1"); (self.root/"in/2.png").write_bytes(b"2")
  recipe=video_frames_recipe(self.root,["in/1.png","in/2.png"],"out/a.mp4",{"status":"owned"},fps=24,duration=1)
  self.assertEqual([x["path"] for x in recipe["params"]["frames"]],["in/1.png","in/2.png"]); self.assertTrue(recipe["params"]["ordered"])
  (self.root/"in/2.png").write_bytes(b"changed")
  with self.assertRaises(ValueError): run_recipe(self.root,recipe)

if __name__ == "__main__": unittest.main()
