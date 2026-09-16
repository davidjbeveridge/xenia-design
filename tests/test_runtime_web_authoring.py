import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "skills/xenia-design-director"))

from runtime.web_authoring import build_project, validate_web_spec


def spec():
    return {
        "schema_version": 1,
        "identity": {"name": "Field Notes", "colors": {"foreground": "#102030", "background": "#f4f1e8"}, "type": {"family": "system-ui", "size": 16}},
        "content": {"title": "A <decision>", "intro": "Compare <signals> safely", "synthetic_disclosure": "Synthetic explanatory material.", "claims": [{"id": "c1", "text": "The first signal is illustrative.", "source": "synthetic"}]},
        "scene": {"width": 640, "height": 400, "states": [{"id": "start", "objects": [{"id": "signal", "anchor": "signal", "x": 10, "y": 20, "scale": 1, "opacity": 1, "claim_ids": ["c1"]}]}, {"id": "focus", "objects": [{"id": "signal", "anchor": "signal", "x": 300, "y": 120, "scale": 1.2, "opacity": 1, "claim_ids": ["c1"]}]}], "transitions": [{"from": "start", "to": "focus"}]},
        "sources": [],
    }


def visual_spec():
    data = spec()
    data["content"]["claims"].append({"id": "c2", "text": "The second signal is illustrative.", "source": "synthetic"})
    labels = [
        "A deliberately long first signal label that must remain visible at every viewport width",
        "A deliberately long second signal label that must remain visible at every viewport width",
    ]
    for index, state in enumerate(data["scene"]["states"]):
        state["objects"][0]["anchor"] = labels[0]
        state["objects"].append({"id": "context", "anchor": labels[1], "x": 320 if index == 0 else 460, "y": 220 if index == 0 else 270, "scale": 1, "opacity": 1, "claim_ids": ["c2"]})
    return data


class WebAuthoringTests(unittest.TestCase):
    def test_validation_and_claim_refs(self):
        normalized = validate_web_spec(spec())
        self.assertEqual(normalized["scene"]["states"][1]["id"], "focus")
        bad = spec()
        bad["scene"]["states"][0]["objects"][0]["claim_ids"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "unknown claim reference"):
            validate_web_spec(bad)

    def test_rejects_injection_and_paths(self):
        bad = spec()
        bad["identity"]["type"]["family"] = "system-ui; color:red"
        with self.assertRaises(ValueError):
            validate_web_spec(bad)

    def test_rejects_unknown_fields_nonfinite_values_and_unbounded_content(self):
        for mutate in (
            lambda data: data.update(unexpected=True),
            lambda data: data["scene"].update(unexpected=True),
            lambda data: data["scene"]["states"][0]["objects"][0].update(unexpected=True),
            lambda data: data["scene"]["states"][0]["objects"][0].update(x=float("inf")),
            lambda data: data["content"].update(title="x" * 241),
        ):
            bad = spec()
            mutate(bad)
            with self.assertRaises(ValueError):
                validate_web_spec(bad)
        bad = spec()
        bad["sources"] = [{"path": "../secret", "sha256": "a" * 64}]
        with self.assertRaises(ValueError):
            validate_web_spec(bad)

    def test_fresh_project_outputs_and_preserves_input(self):
        original = json.loads(json.dumps(spec()))
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "scene"
            result = build_project(spec(), out)
            self.assertEqual(result["files"], ["index.html", "styles.css", "scene.json", "entry.mjs", "scene-player.mjs", "receipt.json"])
            self.assertEqual(spec(), original)
            self.assertIn("&lt;decision&gt;", (out / "index.html").read_text())
            self.assertNotIn("<decision>", (out / "index.html").read_text())
            self.assertEqual(json.loads((out / "scene.json").read_text())["states"][0]["id"], "start")
            receipt = json.loads((out / "receipt.json").read_text())
            self.assertEqual(receipt["files"]["index.html"], hashlib.sha256((out / "index.html").read_bytes()).hexdigest())
            with self.assertRaises(ValueError):
                build_project(spec(), out)

    def test_sources_are_hash_checked_before_output(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "root"
            root.mkdir()
            source = root / "brief.json"
            source.write_text("original")
            data = spec()
            data["sources"] = [{"path": "brief.json", "sha256": hashlib.sha256(b"original").hexdigest()}]
            build_project(data, "out", project_root=root)
            build_project(data, root / "absolute-out", project_root=root)
            source.write_text("changed")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                build_project(data, "out2", project_root=root)

    def test_project_root_rejects_outside_output_and_all_symlink_components(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "root"
            root.mkdir()
            source = root / "brief.json"
            source.write_text("original")
            data = spec()
            data["sources"] = [{"path": "brief.json", "sha256": hashlib.sha256(b"original").hexdigest()}]
            with self.assertRaisesRegex(ValueError, "inside project_root"):
                build_project(data, Path(td) / "outside", project_root=root)
            (root / "linked-source").symlink_to(source)
            data["sources"][0]["path"] = "linked-source"
            with self.assertRaisesRegex(ValueError, "symlink"):
                build_project(data, "output", project_root=root)
            data["sources"][0]["path"] = "brief.json"
            (root / "linked-output").symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "symlink"):
                build_project(data, "linked-output/output", project_root=root)

    def test_existing_empty_output_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "scene"
            out.mkdir()
            with self.assertRaisesRegex(ValueError, "never replaced"):
                build_project(spec(), out)

    def test_real_playwright_viewport_matrix(self):
        script = r'''
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import {chromium} from "playwright";
const root=process.env.XENIA_PROJECT; const server=http.createServer((req,res)=>{const name=decodeURIComponent(new URL(req.url,"http://127.0.0.1").pathname).replace(/^\//,""); if(!name||name.includes("..")){res.statusCode=404;return res.end("not found");} const file=path.join(root,name); if(!fs.existsSync(file)){res.statusCode=404;return res.end("not found");} const mime=name.endsWith(".html")?"text/html":name.endsWith(".mjs")?"text/javascript":name.endsWith(".json")?"application/json":"text/css"; res.setHeader("content-type",mime); res.end(fs.readFileSync(file));});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve)); const port=server.address().port; const browser=await chromium.launch({headless:true});
try {
  for (const width of [320,390,768,1024,1440]) {
    const page=await browser.newPage({viewport:{width,height:700}});
    const errors=[]; page.on("pageerror",e=>errors.push(String(e))); page.on("console",m=>{if(m.type()==="error")errors.push(m.text())});
    await page.goto(`http://127.0.0.1:${port}/index.html`);
    await page.waitForFunction(()=>document.querySelector("#state-label")?.textContent==="State: start");
    if (await page.locator("#title").textContent()!=="A <decision>") throw Error("escaped title was not restored as text");
    if (!(await page.locator("#disclosure").textContent()).includes("Synthetic")) throw Error("disclosure missing");
    if (await page.locator("#claims li").count()!==2) throw Error("claims missing");
    await page.locator("#stage").focus(); await page.keyboard.press("ArrowRight");
    if (await page.locator("#state-label").textContent()!=="State: focus") throw Error("keyboard did not advance scene state");
    await page.locator("#previous").click();
    if (await page.locator("#state-label").textContent()!=="State: start") throw Error("previous did not restore scene state");
    await page.locator("#next").click(); await page.locator("#reduced").click();
    if (await page.locator("#reduced").getAttribute("aria-pressed")!=="true") throw Error("reduced-motion state was not exposed");
    if (await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)) throw Error("horizontal overflow");
    const result=await page.evaluate(()=>{const stage=document.querySelector("#stage").getBoundingClientRect(),objects=[...document.querySelectorAll("#stage .scene-object")].map(e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,text:e.textContent}});return {stage,objects}});
    if (result.objects.length!==2 || result.objects.some(b=>b.left<result.stage.left||b.right>result.stage.right||b.top<result.stage.top||b.bottom>result.stage.bottom||!b.text)) throw Error("clipped or hidden label/object");
    if (result.objects[0].left<result.objects[1].right&&result.objects[0].right>result.objects[1].left&&result.objects[0].top<result.objects[1].bottom&&result.objects[0].bottom>result.objects[1].top) throw Error("scene labels overlap");
    if (process.env.XENIA_PROOF_DIR) {
      fs.mkdirSync(process.env.XENIA_PROOF_DIR,{recursive:true});
      await page.screenshot({path:path.join(process.env.XENIA_PROOF_DIR,`web-author-${width}.png`),fullPage:true});
    }
    await page.setViewportSize({width:Math.max(320,width-1),height:700}); await page.waitForTimeout(25);
    if (await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)) throw Error("resize caused horizontal overflow");
    if (errors.length) throw Error(errors.join(";")); await page.close();
  }
} finally {await browser.close(); await new Promise(resolve=>server.close(resolve));}
'''
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "scene"
            build_project(visual_spec(), out)
            env = dict(os.environ, XENIA_PROJECT=str(out))
            script_path = Path(__file__).parent / ".runtime_web_authoring_browser_matrix.mjs"
            script_path.write_text(script)
            try:
                syntax = subprocess.run(["node", "--check", str(script_path)], check=False, capture_output=True, text=True)
                if syntax.returncode:
                    raise AssertionError(f"browser script syntax failed: {syntax.stderr!r}")
                result = subprocess.run(["node", str(script_path)], check=False, env=env, timeout=30, capture_output=True, text=True)
            finally:
                script_path.unlink(missing_ok=True)
            if result.returncode:
                raise AssertionError(f"browser script failed ({result.returncode}); stderr_len={len(result.stderr)} stderr={result.stderr!r}; stdout={result.stdout!r}")


if __name__ == "__main__":
    unittest.main()
