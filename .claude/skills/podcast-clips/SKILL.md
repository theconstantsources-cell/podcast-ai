---
name: podcast-clips
description: >
  Turn a raw long-form podcast video into short-form, vertical (9:16) clips with
  burned-in subtitles. Use when the user has a recorded episode and wants
  Reels/Shorts/TikTok-ready highlights cut from it. Covers transcription,
  editorial highlight selection, vertical reframing, and subtitle burn-in.
---

# Podcast Clips — raw episode → short-form highlights

This skill exists because the upstream Claude Code Video Toolkit *generates*
videos from scratch but has **no podcast-editing prompt**. This is the missing
piece: an *editing* workflow that starts from real recorded footage.

## When to use

The user has a raw podcast/interview recording (video or audio) and wants a
"shorter version" — i.e. a handful of standalone highlight clips formatted for
vertical social feeds, with subtitles.

## The pipeline (3 stages)

```
raw episode ──▶ transcribe ──▶ select highlights ──▶ cut + subtitle ──▶ clips
              (faster-whisper)   (you, editorially)     (ffmpeg)        (9:16 mp4)
```

Scripts live in `tools/`. Run them directly, or drive the whole thing with
`tools/pipeline.py`.

### 1. Transcribe → word-timed `transcript.json`

```bash
python tools/transcribe.py RAW.mp4 -o out/transcript.json -m base
```

- Model sizes: `tiny` (fast/rough) → `base` (default) → `small`/`medium`
  (better punctuation & timing). First run downloads the model from Hugging Face.
- Word-level timestamps are required — subtitles and clip boundaries depend on
  them. `transcribe.py` always requests them.

### 2. Select highlights → `highlights.json`

Two ways, pick per situation:

**A. Editorial (preferred when quality matters).** Read `transcript.json`
yourself and choose the moments a human editor would. Write `highlights.json`:

```json
{"clips": [
  {"start": 132.4, "end": 168.0, "title": "The busy vs productive trap",
   "reason": "self-contained insight, strong hook, clean in/out"}
]}
```

Editorial selection rules:
- **Start on a clean sentence boundary; never mid-thought.** End on a complete
  point. A clip must make sense to someone who never heard the episode.
- **First 2 seconds are a hook** — a question, a bold claim, or tension.
  "No throat-clearing" (borrowed from the toolkit's short-form guidance).
- **One idea per clip.** Target **18–60s** (sweet spot ~25–40s).
- Prefer self-contained takeaways, surprising statements, stories, hot takes.
- Avoid cross-talk, names/context the viewer won't have, and dead air.

**B. Automatic (fast default).** Heuristic scorer — hooks, insight cue words,
speech density, duration band:

```bash
python tools/find_highlights.py out/transcript.json -o out/highlights.json -n 3 \
  --min-len 18 --max-len 60
```

### 3. Cut vertical clips with subtitles → `out/clips/*.mp4`

```bash
python tools/make_clips.py RAW.mp4 out/highlights.json -t out/transcript.json -o out/clips
```

- Center-crops the source to **9:16**, scales to **1080×1920**.
- Builds a **per-clip SRT** (timestamps rebased to each clip's start) and burns
  it in — bottom-anchored, bold, high-contrast (simple subtitle style).
- **Re-encodes** every cut (libx264, CRF 20, yuv420p, +faststart). Stream-copy
  is avoided on purpose: it drops frames when the cut isn't on a keyframe.
- `--no-subs` renders clean clips without burned-in text.

### One-shot

```bash
python tools/pipeline.py RAW.mp4 -o out -n 3 -m base
# reuse an existing transcript (skip Whisper):
python tools/pipeline.py RAW.mp4 --transcript out/transcript.json -o out -n 3
```

## Tuning knobs

| Want | Do |
|------|----|
| More/fewer clips | `-n` |
| Different lengths | `--min-len` / `--max-len` |
| Better timing/punctuation | bigger `-m` model (`small`/`medium`) |
| No captions | `--no-subs` |
| Square (1:1) or different canvas | edit `vertical_crop_filter` in `lib/media.py` |
| Subtitle look | edit `SUB_STYLE` in `tools/make_clips.py` |

## Quality checklist (before handing clips back)

- Each clip starts/ends on a full sentence; the hook lands in the first ~2s.
- Subtitles are in sync and readable (extract a mid-clip frame to eyeball it).
- 1080×1920, has audio, plays in a feed without context.
- No clip exceeds the platform's limit (Reels/TikTok ≤ 90s; aim 20–45s).

## Demo

`examples/sample-demo/make_sample.py` builds a synthetic raw episode (offline
espeak-ng speech) plus a ground-truth `transcript.json`, so the select→cut→
subtitle stages run end-to-end even where Whisper models can't be downloaded.
