"""Thin ffmpeg/ffprobe helpers shared across the podcast toolkit.

Recipes here follow the Claude Code Video Toolkit FFmpeg skill conventions:
re-encode (don't stream-copy) when trimming so cuts land on exact frames,
and ship web-friendly output (yuv420p + faststart).
"""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass


def _require(binary: str) -> str:
    path = shutil.which(binary)
    if not path:
        raise RuntimeError(
            f"`{binary}` not found on PATH. Install ffmpeg "
            "(e.g. `apt-get install ffmpeg`) before running the toolkit."
        )
    return path


def run(cmd: list[str], quiet: bool = True) -> subprocess.CompletedProcess:
    """Run a command, raising with captured stderr on failure."""
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-12:]
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd[:4])} ...\n"
            + "\n".join(tail)
        )
    if not quiet and proc.stderr:
        print(proc.stderr.strip()[-400:])
    return proc


@dataclass
class MediaInfo:
    duration: float
    width: int
    height: int
    has_audio: bool


def probe(path: str) -> MediaInfo:
    """Return basic media info via ffprobe."""
    ff = _require("ffprobe")
    out = run(
        [ff, "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", path]
    ).stdout
    data = json.loads(out)
    duration = float(data.get("format", {}).get("duration", 0.0) or 0.0)
    width = height = 0
    has_audio = False
    for s in data.get("streams", []):
        if s.get("codec_type") == "video" and not width:
            width = int(s.get("width", 0) or 0)
            height = int(s.get("height", 0) or 0)
            if not duration:
                duration = float(s.get("duration", 0.0) or 0.0)
        if s.get("codec_type") == "audio":
            has_audio = True
    return MediaInfo(duration=duration, width=width, height=height, has_audio=has_audio)


def ffmpeg() -> str:
    return _require("ffmpeg")


def vertical_crop_filter(width: int, height: int, out_w: int = 1080, out_h: int = 1920) -> str:
    """Build a center-crop-to-9:16 + scale filter for a source of (width, height).

    Crops the widest 9:16 window centered horizontally (keeps the speaker who
    is typically framed center), then scales to the target portrait canvas.
    Falls back to scale+pad when the source is already narrower than 9:16.
    """
    target_ar = 9 / 16
    if width and height and (width / height) > target_ar:
        # Source is wider than 9:16 -> crop width.
        crop_w = f"floor(ih*{9}/{16}/2)*2"
        crop = f"crop={crop_w}:ih:(iw-floor(ih*9/16/2)*2)/2:0"
        return f"{crop},scale={out_w}:{out_h}:flags=lanczos,setsar=1"
    # Source is portrait/square or unknown -> scale to fit, pad to canvas.
    return (
        f"scale={out_w}:{out_h}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
    )
