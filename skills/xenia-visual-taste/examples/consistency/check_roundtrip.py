#!/usr/bin/env python3
"""Check measured Chrome styles, copy, and layout for shared component renders."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--chrome", default=os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
args = p.parse_args()
file = Path(__file__).resolve().with_name("roundtrip.html").as_uri()
results = {}
for width in (1200, 500):
    with tempfile.TemporaryDirectory() as profile:
        markup = subprocess.run(
            [args.chrome, "--headless", "--disable-gpu", "--no-first-run", "--disable-background-networking",
             f"--user-data-dir={profile}", f"--window-size={width},820", "--dump-dom", file],
            check=True, capture_output=True, text=True, timeout=30,
        ).stdout
    measured = json.loads(re.search(r'id="measurement">(.*?)</pre>', markup)[1])
    iso, comp, drift = (measured[k] for k in ("isolated", "composed", "drift"))
    def style_differences(a, b):
        ea, eb = (m["elements"] for m in (a, b))
        return {f"{role}.{prop}":(value,eb[role]["styles"][prop])
                for role in ea for prop,value in ea[role]["styles"].items()
                if value != eb[role]["styles"][prop]}
    same = style_differences(iso, comp)
    negative = style_differences(iso, drift)
    roles = comp["elements"]
    shared_shell = {p:roles["panel"]["styles"][p] == roles["events"]["styles"][p]
                    for p in ("borderRadius","paddingTop","paddingLeft","fontFamily","borderTopWidth")}
    different_fill = roles["panel"]["styles"]["backgroundColor"] != roles["events"]["styles"]["backgroundColor"]
    layout = roles["panel"]["left"] == roles["events"]["left"] and roles["panel"]["width"] == roles["events"]["width"]
    results[str(width)] = {
        "actual_viewport":comp["viewport"], "same_role_checks":30, "same_role_mismatches":same,
        "negative_control_mismatches":negative, "cross_role_shared_tokens":shared_shell,
        "cross_role_distinct_semantic_fill":different_fill, "aligned_panel_bounds":layout,
        "copy_preserved":iso["wording"] == comp["wording"], "event_target_present":comp["eventTarget"],
        "comp_overflow":any(v["overflow"] for v in roles.values()),
    }
print(json.dumps(results, indent=2))
assert all(not r["same_role_mismatches"] and len(r["negative_control_mismatches"]) == 4 and
    all(r["cross_role_shared_tokens"].values()) and r["cross_role_distinct_semantic_fill"] and
    r["aligned_panel_bounds"] and r["copy_preserved"] and r["event_target_present"] and
    not r["comp_overflow"] for r in results.values())
