#!/usr/bin/env python3
"""Pick short-form highlight clips from a word-timed transcript.

This is the *automatic* selector: it scores candidate windows and returns the
top non-overlapping ones. For editorial/AI-driven selection, Claude can read
transcript.json directly (see .claude/skills/podcast-clips/SKILL.md) and write
highlights.json by hand — this script is the deterministic fallback / default.

Heuristic favours clips that:
  - start cleanly at the beginning of a sentence (no mid-thought cuts),
  - open with a hook (a question, or a strong opener word),
  - sit inside the target duration band,
  - are dense with speech (engaging, not full of dead air),
  - contain "insight" cue words (because, realize, secret, mistake, ...).

Output (highlights.json):
{"clips": [{"start": 12.0, "end": 41.5, "duration": 29.5,
            "score": 7.4, "title": "...", "reason": "..."}]}
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HOOK_OPENERS = {
    "how", "why", "what", "when", "the", "here", "this", "imagine", "most",
    "everyone", "nobody", "people", "you", "if", "ever", "ever", "let", "i",
}
INSIGHT_WORDS = {
    "because", "realize", "realized", "secret", "mistake", "mistakes", "truth",
    "actually", "surprising", "surprisingly", "key", "important", "lesson",
    "learned", "discover", "discovered", "insight", "powerful", "biggest",
    "never", "always", "the reason", "turns out", "problem", "solution",
}


def _sentences(segments: list[dict]) -> list[dict]:
    """Re-split segment text into sentences, keeping approximate timing.

    Distributes a segment's time window across its sentences by character share.
    """
    sents: list[dict] = []
    for seg in segments:
        text = seg["text"].strip()
        if not text:
            continue
        parts = re.split(r"(?<=[.!?])\s+", text)
        parts = [p for p in parts if p.strip()]
        if not parts:
            continue
        total_chars = sum(len(p) for p in parts) or 1
        t = seg["start"]
        span = max(0.001, seg["end"] - seg["start"])
        for p in parts:
            share = len(p) / total_chars
            dur = span * share
            sents.append({"start": round(t, 3), "end": round(t + dur, 3), "text": p.strip()})
            t += dur
    return sents


def _score(text: str, duration: float, words: int, target_min: float, target_max: float) -> float:
    low = text.lower()
    score = 0.0
    # Hook: first word.
    first = re.findall(r"[a-z']+", low)
    if first:
        if first[0] in HOOK_OPENERS:
            score += 1.5
    if "?" in text:
        score += 1.5
    # Insight cue words.
    score += sum(0.8 for w in INSIGHT_WORDS if w in low)
    # Speech density (words per second) — reward lively, penalize dead air.
    wps = words / duration if duration else 0
    if 2.0 <= wps <= 4.0:
        score += 1.2
    elif wps < 1.2:
        score -= 1.0
    # Duration band.
    if target_min <= duration <= target_max:
        score += 1.5
    else:
        # soft penalty proportional to distance from band
        if duration < target_min:
            score -= (target_min - duration) / target_min
        else:
            score -= (duration - target_max) / target_max
    return round(score, 3)


def _title(text: str, limit: int = 60) -> str:
    t = " ".join(text.split())
    if len(t) > limit:
        t = t[:limit].rsplit(" ", 1)[0] + "..."
    return t


def find_highlights(transcript: dict, num: int, min_len: float, max_len: float) -> list[dict]:
    sents = _sentences(transcript.get("segments", []))
    words = transcript.get("words", [])

    def word_count(start: float, end: float) -> int:
        return sum(1 for w in words if start <= (w["start"] + w["end"]) / 2 <= end)

    # Build candidate windows: greedily grow from each sentence start until the
    # window length enters the target band; emit a candidate at each step that
    # lands within [min_len, max_len].
    candidates: list[dict] = []
    n = len(sents)
    for i in range(n):
        start = sents[i]["start"]
        text_parts: list[str] = []
        for j in range(i, n):
            end = sents[j]["end"]
            text_parts.append(sents[j]["text"])
            dur = end - start
            if dur < min_len:
                continue
            if dur > max_len:
                break
            text = " ".join(text_parts)
            wc = word_count(start, end)
            candidates.append({
                "start": round(start, 3),
                "end": round(end, 3),
                "duration": round(dur, 3),
                "score": _score(text, dur, wc, min_len, max_len),
                "title": _title(text),
                "reason": _reason(text, dur, wc),
            })

    candidates.sort(key=lambda c: c["score"], reverse=True)

    # Greedy non-overlapping selection.
    chosen: list[dict] = []
    for c in candidates:
        if any(not (c["end"] <= s["start"] or c["start"] >= s["end"]) for s in chosen):
            continue
        chosen.append(c)
        if len(chosen) >= num:
            break
    chosen.sort(key=lambda c: c["start"])  # chronological order for output
    return chosen


def _reason(text: str, dur: float, words: int) -> str:
    low = text.lower()
    bits = []
    if "?" in text:
        bits.append("opens with a question")
    hits = [w for w in INSIGHT_WORDS if w in low]
    if hits:
        bits.append("insight cues: " + ", ".join(sorted(set(hits))[:3]))
    bits.append(f"{dur:.0f}s, {words} words")
    return "; ".join(bits)


def main() -> None:
    ap = argparse.ArgumentParser(description="Select highlight clips from transcript.json")
    ap.add_argument("transcript", help="transcript.json from transcribe.py")
    ap.add_argument("-o", "--out", default="highlights.json")
    ap.add_argument("-n", "--num", type=int, default=3, help="number of clips (default 3)")
    ap.add_argument("--min-len", type=float, default=18.0, help="min clip seconds")
    ap.add_argument("--max-len", type=float, default=60.0, help="max clip seconds")
    args = ap.parse_args()

    transcript = json.loads(Path(args.transcript).read_text())
    clips = find_highlights(transcript, args.num, args.min_len, args.max_len)
    if not clips:
        sys.exit("No candidate clips found in the target duration band. "
                 "Try widening --min-len/--max-len.")
    Path(args.out).write_text(json.dumps({"clips": clips}, indent=2))
    print(f"[highlights] selected {len(clips)} clip(s) -> {args.out}")
    for i, c in enumerate(clips, 1):
        print(f"  #{i} {c['start']:6.1f}-{c['end']:6.1f}s  "
              f"score {c['score']:.1f}  {c['title']}")


if __name__ == "__main__":
    main()
