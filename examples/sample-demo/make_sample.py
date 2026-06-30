#!/usr/bin/env python3
"""Generate a self-contained sample "raw podcast" video for the demo.

Real transcription needs a Whisper model (downloaded from Hugging Face). So the
toolkit's repo can be demoed anywhere, this script also emits a ground-truth
transcript.json with per-word timing derived from the synthesized speech — so
the highlight-selection -> vertical-clip -> subtitle stages run end-to-end even
where the model can't be fetched.

Speech: espeak-ng (offline). Visuals: a simple talking-head-style card with an
animated audio waveform (ffmpeg showwaves). Output: examples/sample-demo/out/.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
from lib import media  # noqa: E402

# A mock two-host podcast transcript with a few genuinely "clippable" moments
# (a question hook, an insight, a strong takeaway).
SCRIPT = [
    "Welcome back to the show, today we are talking about focus.",
    "So here is a question, why do most people struggle to finish what they start?",
    "I think the biggest mistake is that people confuse being busy with being productive.",
    "Right, and the truth is that doing fewer things actually gets you more results.",
    "Because every time you switch tasks, your brain pays a hidden tax in attention.",
    "The reason deep work matters is that it compounds, one focused hour beats five distracted ones.",
    "So the secret is simple, protect one block of time and guard it like it is sacred.",
    "That is a powerful idea, and honestly it changed how I run my entire week.",
    "Anyway, let us take a quick break and we will be right back after this.",
    "Okay we are back, let us get into the listener questions for this episode.",
]
WORDS_PER_SEC = 2.6  # espeak-ng default pacing estimate for word timing
GAP = 0.18           # silence inserted between sentences


def _require(binary: str) -> str:
    p = shutil.which(binary)
    if not p:
        sys.exit(f"`{binary}` required for the sample but not found on PATH.")
    return p


def synth_sentence(text: str, wav_path: Path) -> float:
    """Synthesize one sentence with espeak-ng; return its duration (s)."""
    espeak = _require("espeak-ng")
    subprocess.run([espeak, "-s", "150", "-w", str(wav_path), text], check=True,
                   capture_output=True)
    return media.probe(str(wav_path)).duration


def build() -> None:
    out = HERE / "out"
    work = out / "work"
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)

    # 1) Synthesize each sentence, record timing, build word-level transcript.
    seg_wavs: list[Path] = []
    segments: list[dict] = []
    words: list[dict] = []
    t = 0.0
    for idx, sentence in enumerate(SCRIPT):
        wav = work / f"seg_{idx:02d}.wav"
        dur = synth_sentence(sentence, wav)
        seg_wavs.append(wav)
        seg_start, seg_end = t, t + dur
        segments.append({"start": round(seg_start, 3), "end": round(seg_end, 3),
                         "text": sentence})
        # Distribute words evenly across the sentence window.
        toks = sentence.split()
        per = dur / max(1, len(toks))
        wt = seg_start
        for tok in toks:
            words.append({"start": round(wt, 3), "end": round(wt + per, 3),
                          "word": (" " if wt > seg_start else "") + tok})
            wt += per
        t = seg_end + GAP

    total = round(t, 3)
    transcript = {"language": "en", "duration": total,
                  "segments": segments, "words": words}
    (out / "transcript.json").write_text(json.dumps(transcript, indent=2))

    # 2) Concatenate sentence wavs with short gaps -> full podcast audio.
    concat_list = work / "concat.txt"
    silence = work / "silence.wav"
    ff = media.ffmpeg()
    subprocess.run([ff, "-y", "-f", "lavfi", "-i",
                    f"anullsrc=r=22050:cl=mono", "-t", f"{GAP}", str(silence)],
                   check=True, capture_output=True)
    lines = []
    for w in seg_wavs:
        lines.append(f"file '{w}'")
        lines.append(f"file '{silence}'")
    concat_list.write_text("\n".join(lines) + "\n")
    audio = out / "podcast_audio.wav"
    subprocess.run([ff, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
                    "-ar", "44100", "-ac", "2", str(audio)], check=True, capture_output=True)

    # 3) Build a 1280x720 "raw episode" video: gradient bg + title + live waveform.
    raw = out / "raw_episode.mp4"
    title = "THE FOCUS SHOW  |  Ep. 42"
    vf = (
        "[0:a]showwaves=s=1280x240:mode=cline:colors=0x5AC8FA:rate=25[wave];"
        "color=c=0x0B1622:s=1280x720:d={dur}[bg];"
        "[bg]drawtext=text='{title}':fontcolor=white:fontsize=46:"
        "x=(w-text_w)/2:y=120:box=1:boxcolor=0x0B1622@0.0[bg2];"
        "[bg2][wave]overlay=0:H-240:shortest=1[v]"
    ).format(dur=total, title=title)
    subprocess.run([
        ff, "-y", "-i", str(audio),
        "-filter_complex", vf, "-map", "[v]", "-map", "0:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "160k", "-shortest", str(raw),
    ], check=True, capture_output=True)

    print(f"[sample] raw episode : {raw}")
    print(f"[sample] transcript  : {out / 'transcript.json'} "
          f"({len(words)} words, {total:.1f}s)")
    print("[sample] next: python tools/pipeline.py "
          f"{raw} --transcript {out / 'transcript.json'} -o {out} -n 3")


if __name__ == "__main__":
    build()
