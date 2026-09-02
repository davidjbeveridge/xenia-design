#!/usr/bin/env python3
"""Probe video metadata and generate a deterministic frame contact sheet via ffmpeg."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def require(binary: str) -> str:
    path = shutil.which(binary)
    if not path:
        raise RuntimeError(f"required executable not found: {binary}")
    return path


def run_json(command: list[str]) -> dict[str, Any]:
    result = subprocess.run(command, check=True, text=True, capture_output=True)
    data = json.loads(result.stdout)
    if not isinstance(data, dict):
        raise RuntimeError("unexpected JSON output")
    return data


def probe(path: Path) -> dict[str, Any]:
    ffprobe = require("ffprobe")
    raw = run_json([
        ffprobe, "-v", "error", "-show_entries",
        "format=duration,size,bit_rate,format_name:stream=index,codec_type,codec_name,width,height,pix_fmt,r_frame_rate,avg_frame_rate,bit_rate,nb_frames",
        "-of", "json", str(path)
    ])
    video_streams = [s for s in raw.get("streams", []) if s.get("codec_type") == "video"]
    audio_streams = [s for s in raw.get("streams", []) if s.get("codec_type") == "audio"]
    return {
        "path": str(path),
        "format": raw.get("format", {}),
        "video_streams": video_streams,
        "audio_streams": audio_streams,
        "has_audio": bool(audio_streams),
        "has_alpha_hint": any("a" in str(s.get("pix_fmt", "")) for s in video_streams),
    }


def duration_seconds(metadata: dict[str, Any]) -> float:
    try:
        return float(metadata["format"]["duration"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("video duration is unavailable") from exc


def contact_sheet(path: Path, out: Path, frames: int, width: int) -> dict[str, Any]:
    if frames < 2 or frames > 100:
        raise ValueError("frames must be between 2 and 100")
    ffmpeg = require("ffmpeg")
    metadata = probe(path)
    duration = duration_seconds(metadata)
    columns = math.ceil(math.sqrt(frames * 16 / 9))
    rows = math.ceil(frames / columns)
    fps = frames / max(duration, 0.001)
    vf = f"fps={fps:.8f},scale={width}:-1:flags=lanczos,tile={columns}x{rows}:nb_frames={frames}:padding=8:margin=8"
    out.parent.mkdir(parents=True, exist_ok=True)
    command = [ffmpeg, "-y", "-v", "error", "-i", str(path), "-frames:v", "1", "-vf", vf, str(out)]
    subprocess.run(command, check=True)
    return {
        "path": str(path),
        "output": str(out),
        "frames": frames,
        "columns": columns,
        "rows": rows,
        "duration_seconds": duration,
        "filter": vf,
    }


def write_payload(payload: dict[str, Any], out: Path | None) -> None:
    text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    else:
        print(text, end="")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_probe = sub.add_parser("probe")
    p_probe.add_argument("video", type=Path)
    p_probe.add_argument("--out", type=Path)
    p_sheet = sub.add_parser("contact-sheet")
    p_sheet.add_argument("video", type=Path)
    p_sheet.add_argument("--out", type=Path, required=True)
    p_sheet.add_argument("--frames", type=int, default=12)
    p_sheet.add_argument("--width", type=int, default=320)
    p_sheet.add_argument("--metadata-out", type=Path)
    args = parser.parse_args()

    try:
        if not args.video.is_file():
            raise FileNotFoundError(args.video)
        if args.command == "probe":
            write_payload(probe(args.video), args.out)
        else:
            payload = contact_sheet(args.video, args.out, args.frames, args.width)
            write_payload(payload, args.metadata_out)
        return 0
    except (FileNotFoundError, RuntimeError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"video_tools: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
