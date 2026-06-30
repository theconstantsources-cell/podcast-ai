#!/usr/bin/env python3
"""Cut vertical 9:16 short-form clips with burned-in subtitles.

Reads highlights.json (clip start/end) + transcript.json (word timing), then
for each clip:
  1. builds a per-clip SRT (timestamps rebased to the clip start),
  2. center-crops the source to 9:16, scales to 1080x1920,
  3. burns the subtitles in, re-encoding (yuv420p + faststart) for web/social.

Re-encoding (not stream-copy) is deliberate: stream-copy can drop frames when
the cut point isn't on a keyframe (per the FFmpeg skill's trimming guidance).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import media, srt  # noqa: E402

# Subtitle style: bottom-anchored, large, high-contrast with a soft box.
SUB_STYLE = (
    "FontName=DejaVu Sans,Fontsize=15,Bold=1,PrimaryColour=&H00FFFFFF,"
    "OutlineColour=&H00000000,BackColour=&H80000000,BorderStyle=3,Outline=2,"
    "Shadow=0,Alignment=2,MarginV=120"
)


def slugify(text: str, limit: int = 40) -> str:
    keep = "".join(c if c.isalnum() or c in " -_" else "" for c in text).strip()
    keep = "-".join(keep.split())
    return (keep[:limit] or "clip").lower().strip("-")


def make_clip(src: str, clip: dict, words: list[dict], out_path: Path,
              info: media.MediaInfo, burn_subs: bool = True) -> Path:
    start, end = clip["start"], clip["end"]
    out_path.parent.mkdir(parents=True, exist_ok=True)

    vfilter = media.vertical_crop_filter(info.width, info.height)

    if burn_subs:
        cues = srt.rebase(srt.words_to_cues(srt.words_in_range(words, start, end)), start)
        srt_path = out_path.with_suffix(".srt")
        srt_path.write_text(srt.to_srt(cues))
        # ffmpeg subtitles filter needs escaped path + style.
        esc = str(srt_path).replace("\\", "\\\\").replace(":", r"\:").replace("'", r"\'")
        vfilter += f",subtitles='{esc}':force_style='{SUB_STYLE}'"

    cmd = [
        media.ffmpeg(), "-y",
        "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", src,
        "-vf", vfilter,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "160k", "-ac", "2",
        str(out_path),
    ]
    media.run(cmd)
    return out_path


def main() -> None:
    ap = argparse.ArgumentParser(description="Render vertical subtitled clips")
    ap.add_argument("src", help="raw source video")
    ap.add_argument("highlights", help="highlights.json")
    ap.add_argument("-t", "--transcript", required=True, help="transcript.json (for subtitles)")
    ap.add_argument("-o", "--out-dir", default="out/clips")
    ap.add_argument("--no-subs", action="store_true", help="skip burned-in subtitles")
    args = ap.parse_args()

    info = media.probe(args.src)
    clips = json.loads(Path(args.highlights).read_text())["clips"]
    words = json.loads(Path(args.transcript).read_text()).get("words", [])
    out_dir = Path(args.out_dir)

    written = []
    for i, clip in enumerate(clips, 1):
        name = f"clip_{i:02d}_{slugify(clip.get('title', ''))}.mp4"
        out_path = out_dir / name
        print(f"[clips] #{i} {clip['start']:.1f}-{clip['end']:.1f}s -> {out_path}")
        make_clip(args.src, clip, words, out_path, info, burn_subs=not args.no_subs)
        written.append(str(out_path))

    print(f"[clips] rendered {len(written)} clip(s) into {out_dir}/")
    for w in written:
        print(f"  {w}")


if __name__ == "__main__":
    main()
