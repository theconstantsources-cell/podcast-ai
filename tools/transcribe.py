#!/usr/bin/env python3
"""Transcribe a raw podcast video/audio into a word-timed transcript.json.

Uses faster-whisper (CTranslate2). The first run downloads the chosen model
from Hugging Face, so the host needs network access to huggingface.co.

Output schema (transcript.json):
{
  "language": "en",
  "duration": 92.3,
  "segments": [{"start": 0.0, "end": 4.1, "text": "..."}],
  "words":    [{"start": 0.0, "end": 0.3, "word": "Hello"}]
}
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def transcribe(src: str, model_size: str = "base", language: str | None = None,
               compute_type: str = "int8") -> dict:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("faster-whisper not installed. Run: pip install -r requirements.txt")

    print(f"[transcribe] loading model '{model_size}' ...", file=sys.stderr)
    model = WhisperModel(model_size, device="cpu", compute_type=compute_type)
    print(f"[transcribe] transcribing {src} ...", file=sys.stderr)
    segments, info = model.transcribe(
        src, language=language, word_timestamps=True, vad_filter=True,
    )

    seg_list, word_list = [], []
    for seg in segments:
        seg_list.append({
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": seg.text.strip(),
        })
        for w in (seg.words or []):
            word_list.append({
                "start": round(w.start, 3),
                "end": round(w.end, 3),
                "word": w.word,
            })
        print(f"  [{seg.start:6.1f}s] {seg.text.strip()}", file=sys.stderr)

    return {
        "language": info.language,
        "duration": round(info.duration, 3),
        "segments": seg_list,
        "words": word_list,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Transcribe podcast media -> transcript.json")
    ap.add_argument("src", help="raw video or audio file")
    ap.add_argument("-o", "--out", default="transcript.json")
    ap.add_argument("-m", "--model", default="base",
                    help="whisper model: tiny|base|small|medium|large-v3 (default: base)")
    ap.add_argument("-l", "--language", default=None, help="force language code, e.g. en")
    ap.add_argument("--compute-type", default="int8", help="int8|int8_float16|float16|float32")
    args = ap.parse_args()

    data = transcribe(args.src, args.model, args.language, args.compute_type)
    Path(args.out).write_text(json.dumps(data, indent=2))
    print(f"[transcribe] wrote {args.out} "
          f"({len(data['words'])} words, {len(data['segments'])} segments)")


if __name__ == "__main__":
    main()
