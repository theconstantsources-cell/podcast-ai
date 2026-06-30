#!/usr/bin/env python3
"""End-to-end: raw podcast video -> vertical, subtitled short-form clips.

Stages:
  1. transcribe   (faster-whisper)         -> transcript.json
  2. find_highlights (heuristic selector)  -> highlights.json
  3. make_clips   (ffmpeg cut + subtitles) -> out/clips/*.mp4

Pass --transcript to reuse an existing transcript.json and skip stage 1
(useful when Whisper models can't be downloaded, or to iterate on selection).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import transcribe as t_mod  # noqa: E402
from tools import find_highlights as h_mod  # noqa: E402
from tools import make_clips as c_mod  # noqa: E402
from lib import media  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="Podcast raw video -> short-form clips")
    ap.add_argument("src", help="raw podcast video/audio")
    ap.add_argument("-o", "--out-dir", default="out")
    ap.add_argument("-n", "--num", type=int, default=3, help="number of clips")
    ap.add_argument("--min-len", type=float, default=18.0)
    ap.add_argument("--max-len", type=float, default=60.0)
    ap.add_argument("-m", "--model", default="base", help="whisper model size")
    ap.add_argument("-l", "--language", default=None)
    ap.add_argument("--transcript", default=None, help="reuse existing transcript.json")
    ap.add_argument("--no-subs", action="store_true")
    args = ap.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # Stage 1: transcript
    transcript_path = out / "transcript.json"
    if args.transcript:
        data = json.loads(Path(args.transcript).read_text())
        transcript_path.write_text(json.dumps(data, indent=2))
        print(f"[pipeline] reusing transcript {args.transcript} "
              f"({len(data.get('words', []))} words)")
    else:
        data = t_mod.transcribe(args.src, args.model, args.language)
        transcript_path.write_text(json.dumps(data, indent=2))
        print(f"[pipeline] transcript -> {transcript_path}")

    # Stage 2: highlights
    clips = h_mod.find_highlights(data, args.num, args.min_len, args.max_len)
    if not clips:
        sys.exit("[pipeline] no clips in target band; widen --min-len/--max-len")
    highlights_path = out / "highlights.json"
    highlights_path.write_text(json.dumps({"clips": clips}, indent=2))
    print(f"[pipeline] {len(clips)} highlight(s) -> {highlights_path}")
    for i, c in enumerate(clips, 1):
        print(f"   #{i} {c['start']:6.1f}-{c['end']:6.1f}s  score {c['score']:.1f}  {c['title']}")

    # Stage 3: render clips
    info = media.probe(args.src)
    words = data.get("words", [])
    clip_dir = out / "clips"
    for i, clip in enumerate(clips, 1):
        name = f"clip_{i:02d}_{c_mod.slugify(clip.get('title', ''))}.mp4"
        c_mod.make_clip(args.src, clip, words, clip_dir / name, info, burn_subs=not args.no_subs)
        print(f"[pipeline] rendered {clip_dir / name}")

    print(f"\n[pipeline] done. {len(clips)} clip(s) in {clip_dir}/")


if __name__ == "__main__":
    main()
