#!/usr/bin/env python3
"""Measure annotated raster roles; semantic evidence is reviewed separately."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--swiftc", default="swiftc")
args = p.parse_args()
root = Path(__file__).resolve().parent
sources = json.loads((root / "raster-cases.json").read_text())
observed = {}
with tempfile.TemporaryDirectory() as td:
    binary = Path(td) / "inspect-raster"
    subprocess.run([args.swiftc, str(root / "inspect_raster.swift"), "-o", str(binary)], check=True, timeout=45)
    for label, row in sources.items():
        path = root / row["file"]
        coordinates = [f"{x},{y}" for x, y in row["points"].values()]
        result = json.loads(subprocess.check_output([binary, path, *coordinates], timeout=10))
        observed[label] = {"swatches": dict(zip(row["points"], result.pop("rgb"))), **result,
                           "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
for label, row in observed.items():
    ref = sources[label].get("reference")
    if not ref:
        continue
    reference = observed[ref]
    a, b = row["swatches"], reference["swatches"]
    comparable = sorted(set(a) & set(b))
    row["rgb_distance_by_role"] = {k:round(math.dist(a[k], b[k]), 2) for k in comparable}
    row["mean_rgb_distance"] = round(sum(row["rgb_distance_by_role"].values()) / len(comparable), 2)
    ra, rb = sources[label]["warning_bounds"], sources[ref]["warning_bounds"]
    row["warning_width_pct_error"] = round(abs((ra[1]-ra[0])/row["width"] - (rb[1]-rb[0])/reference["width"])*100, 2)
print(json.dumps(observed, indent=2))
