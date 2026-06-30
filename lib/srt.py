"""Build SRT subtitle cues from word-level timestamps.

Simple, readable subtitles (per the user's chosen caption style): a few words
per cue, ~2.5s on screen, broken on sentence punctuation so lines read cleanly.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Cue:
    start: float
    end: float
    text: str


def _fmt(ts: float) -> str:
    if ts < 0:
        ts = 0.0
    h = int(ts // 3600)
    m = int((ts % 3600) // 60)
    s = int(ts % 60)
    ms = int(round((ts - int(ts)) * 1000))
    if ms == 1000:  # rounding guard
        s += 1
        ms = 0
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def words_to_cues(
    words: list[dict],
    max_chars: int = 38,
    max_dur: float = 2.6,
    max_gap: float = 0.7,
) -> list[Cue]:
    """Group word dicts ({'start','end','word'}) into subtitle cues.

    Breaks a cue when it would exceed max_chars / max_dur, when a sentence ends
    (./?/!), or when there's a long silent gap between words.
    """
    cues: list[Cue] = []
    buf: list[dict] = []

    def flush():
        if not buf:
            return
        text = "".join(w["word"] for w in buf).strip()
        text = " ".join(text.split())  # collapse whitespace
        cues.append(Cue(start=buf[0]["start"], end=buf[-1]["end"], text=text))
        buf.clear()

    for w in words:
        word = w.get("word", "")
        if not word.strip():
            continue
        if buf:
            gap = w["start"] - buf[-1]["end"]
            cur_text = "".join(x["word"] for x in buf).strip()
            cur_dur = buf[-1]["end"] - buf[0]["start"]
            if (
                len(cur_text) + len(word) > max_chars
                or cur_dur > max_dur
                or gap > max_gap
            ):
                flush()
        buf.append(w)
        if word.strip().endswith((".", "?", "!")):
            flush()
    flush()
    return cues


def rebase(cues: list[Cue], origin: float) -> list[Cue]:
    """Shift cue timestamps so `origin` becomes 0 (for per-clip SRT files)."""
    out = []
    for c in cues:
        out.append(Cue(start=max(0.0, c.start - origin), end=max(0.0, c.end - origin), text=c.text))
    return out


def to_srt(cues: list[Cue]) -> str:
    lines = []
    for i, c in enumerate(cues, 1):
        lines.append(str(i))
        lines.append(f"{_fmt(c.start)} --> {_fmt(c.end)}")
        lines.append(c.text)
        lines.append("")
    return "\n".join(lines)


def words_in_range(words: list[dict], start: float, end: float) -> list[dict]:
    """Words whose midpoint falls within [start, end]."""
    out = []
    for w in words:
        mid = (w.get("start", 0.0) + w.get("end", 0.0)) / 2
        if start <= mid <= end:
            out.append(w)
    return out
