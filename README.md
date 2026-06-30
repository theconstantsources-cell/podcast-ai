# podcast-ai — raw podcast → short-form clips

Turn a long, raw podcast/interview recording into a handful of **vertical (9:16)
short-form clips with burned-in subtitles**, ready for Reels / Shorts / TikTok.

```
raw episode ──▶ transcribe ──▶ select highlights ──▶ cut + subtitle ──▶ clips
              (faster-whisper)    (auto or by hand)      (ffmpeg)      1080×1920 mp4
```

## Why this exists

It started from the [Claude Code Video Toolkit](https://github.com/digitalsamba/claude-code-video-toolkit),
which is excellent at *generating* videos from a script — but it has **no
podcast-editing capability**. This repo is the missing *editing* half: it starts
from real recorded footage and reuses the toolkit's conventions where they fit:

- **FFmpeg skill** → trimming guidance (re-encode, don't stream-copy), concat,
  fades, vertical export presets.
- **concept-explainer-short template** → short-form pacing ("hook in the first
  sentence, no throat-clearing"), audio-anchored caption timing.

The full editing prompt lives in
[`.claude/skills/podcast-clips/SKILL.md`](.claude/skills/podcast-clips/SKILL.md).

## Install

```bash
pip install -r requirements.txt   # faster-whisper
# system dependency: ffmpeg + ffprobe (apt-get install ffmpeg)
```

The first transcription downloads a Whisper model from Hugging Face, so the host
needs access to `huggingface.co`.

## Quick start

```bash
# one-shot: raw video -> 3 vertical, subtitled clips in out/clips/
python tools/pipeline.py path/to/RAW_EPISODE.mp4 -o out -n 3 -m base
```

Or run the stages individually:

```bash
python tools/transcribe.py     RAW.mp4 -o out/transcript.json -m base
python tools/find_highlights.py out/transcript.json -o out/highlights.json -n 3
python tools/make_clips.py     RAW.mp4 out/highlights.json -t out/transcript.json -o out/clips
```

## Try the demo (no Whisper download needed)

The demo synthesizes a raw episode offline (espeak-ng) **and** a ground-truth
`transcript.json`, so the select → cut → subtitle stages run anywhere:

```bash
python examples/sample-demo/make_sample.py
python tools/pipeline.py \
  examples/sample-demo/out/raw_episode.mp4 \
  --transcript examples/sample-demo/out/transcript.json \
  -o examples/sample-demo/out -n 3 --min-len 8 --max-len 30
# -> examples/sample-demo/out/clips/clip_0*.mp4  (1080x1920, subtitles burned in)
```

## Layout

```
tools/
  transcribe.py       faster-whisper -> word-timed transcript.json
  find_highlights.py  heuristic highlight selector -> highlights.json
  make_clips.py       ffmpeg: 9:16 crop + burned subtitles -> clips/*.mp4
  pipeline.py         run all three stages
lib/
  media.py            ffmpeg/ffprobe helpers, vertical-crop filter
  srt.py              word timings -> readable SRT cues
.claude/skills/podcast-clips/SKILL.md   the editing prompt (the missing piece)
examples/sample-demo/make_sample.py     self-contained demo generator
config.json           defaults (clip count, lengths, model, canvas)
```

## Common tweaks

| Want | How |
|------|-----|
| More/fewer clips | `-n` |
| Different clip lengths | `--min-len` / `--max-len` |
| Better timing/punctuation | larger model: `-m small` or `-m medium` |
| No burned-in subtitles | `--no-subs` |
| Reuse a transcript (skip Whisper) | `--transcript out/transcript.json` |
| Square / other canvas | edit `vertical_crop_filter()` in `lib/media.py` |
| Subtitle styling | edit `SUB_STYLE` in `tools/make_clips.py` |

## Highlight selection: auto vs. editorial

`find_highlights.py` is the automatic default — it scores candidate windows by
hook strength, insight cue words, speech density, and duration fit. For better
results, let Claude read `transcript.json` and write `highlights.json` by hand
using the editorial rules in the skill (clean sentence boundaries, one idea per
clip, strong opening hook).
