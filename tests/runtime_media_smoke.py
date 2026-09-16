#!/usr/bin/env python3
"""Run actual bounded Xenia media transforms and save their verification receipt."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "xenia-design-director"))

from runtime.media import (  # noqa: E402
    audio_recipe,
    image_family_recipe,
    inspect_media,
    run_recipe,
    sha256,
    video_frames_recipe,
    video_recipe,
)


def command(*args: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, capture_output=True, text=True, check=False, timeout=10)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "command failed")
    return result


def write_tone(path: Path, seconds: float = 1.0, rate: int = 44100) -> None:
    samples = int(seconds * rate)
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        output.writeframes(b"".join(int(12000 * math.sin(2 * math.pi * 440 * i / rate)).to_bytes(2, "little", signed=True) for i in range(samples)))


def video_probe(path: Path) -> dict:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is required")
    result = command(ffprobe, "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames,duration", "-of", "json", str(path))
    return json.loads(result.stdout)


def decoded_pixel(video: Path, frame: int, destination: Path) -> tuple[int, int, int]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is required")
    command(ffmpeg, "-nostdin", "-y", "-i", str(video), "-vf", f"select=eq(n\\,{frame})", "-frames:v", "1", str(destination))
    from PIL import Image
    with Image.open(destination) as image:
        return tuple(image.convert("RGB").getpixel((image.width // 2, image.height // 2)))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Retain artifacts in this empty project directory")
    args = parser.parse_args()
    root = args.root.resolve() if args.root else Path(tempfile.mkdtemp(prefix="xenia-media-smoke-"))
    root.mkdir(parents=True, exist_ok=True)
    (root / "in").mkdir(exist_ok=True)
    (root / "out").mkdir(exist_ok=True)
    rights = {"status": "owned"}

    write_tone(root / "in" / "tone.wav")
    audio = run_recipe(root, audio_recipe(root, "in/tone.wav", "out/tone.wav", rights, duration=1, fade_in=.05, fade_out=.05), timeout=10)
    require((root / "out" / "tone.wav").is_file(), "audio transform did not create its output")

    from PIL import Image
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
    frame_names = []
    for index, color in enumerate(colors):
        name = f"in/frame-{index}.png"
        Image.new("RGB", (64, 48), color).save(root / name)
        frame_names.append(name)
    video = run_recipe(root, video_frames_recipe(root, frame_names, "out/ordered.mp4", rights, fps=2, duration=1.5), timeout=10)
    probe = video_probe(root / "out" / "ordered.mp4")
    stream = probe["streams"][0]
    require(int(stream["nb_read_frames"]) == 3, "encoded video frame count is not three")
    require(abs(float(stream["duration"]) - 1.5) < .05, "encoded video duration is not 1.5 seconds")
    first = decoded_pixel(root / "out" / "ordered.mp4", 0, root / "out" / "first.png")
    last = decoded_pixel(root / "out" / "ordered.mp4", 2, root / "out" / "last.png")
    require(first[0] > 180 and first[1] < 80 and first[2] < 80, f"first decoded frame is not red: {first}")
    require(last[2] > 180 and last[0] < 80 and last[1] < 80, f"last decoded frame is not blue: {last}")
    reencoded = run_recipe(root, video_recipe(root, "out/ordered.mp4", "out/reencoded.mp4", rights, fps=2, duration=1.5), timeout=10)
    require((root / "out" / "reencoded.mp4").is_file(), "direct video transform did not create its output")

    source = root / "in" / "source.png"
    Image.new("RGB", (120, 80), (24, 48, 96)).save(source)
    source_hash = sha256(source)
    family = run_recipe(root, image_family_recipe(root, "in/source.png", {"wide": "out/wide.png", "square": "out/square.png"}, rights, crops={"wide": {"size": [96, 48], "focal": [.5, .5]}, "square": {"size": [40, 40], "focal": [.25, .75]}}))
    with Image.open(root / "out" / "wide.png") as wide, Image.open(root / "out" / "square.png") as square:
        require(wide.size == (96, 48), "wide crop dimensions differ")
        require(square.size == (40, 40), "square crop dimensions differ")
    require(sha256(source) == source_hash, "image source changed during crop execution")
    manifest = {item["name"]: item for item in family["outputs_manifest"]}
    require(manifest["wide"]["hash"] == sha256(root / "out" / "wide.png"), "wide crop hash receipt differs")
    require(manifest["square"]["hash"] == sha256(root / "out" / "square.png"), "square crop hash receipt differs")

    receipt = {
        "root": str(root),
        "audio": {"output_hash": audio["output_hash"], "probe": inspect_media(root, "out/tone.wav")},
        "video": {"output_hash": video["output_hash"], "reencoded_hash": reencoded["output_hash"], "probe": probe, "first_pixel": first, "last_pixel": last},
        "crops": family["outputs_manifest"],
    }
    receipt_path = root / "media-smoke-receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True), encoding="utf-8")
    print(receipt_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
