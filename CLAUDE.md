# podcast-ai

Editing toolkit that turns a raw podcast/interview recording into vertical (9:16)
short-form clips with burned-in subtitles. See `README.md` for usage and
`.claude/skills/podcast-clips/SKILL.md` for the full editing prompt/workflow.

## Pipeline

`raw video → transcribe (faster-whisper) → select highlights → cut + subtitle (ffmpeg) → out/clips/*.mp4`

- `tools/pipeline.py` — one-shot orchestrator (`--transcript` reuses a transcript and skips Whisper).
- `tools/transcribe.py` / `find_highlights.py` / `make_clips.py` — individual stages.
- `lib/media.py` (ffmpeg helpers, 9:16 crop) and `lib/srt.py` (word timings → SRT cues).

## Conventions

- **Re-encode every cut** (libx264, CRF 20, yuv420p, +faststart). Never stream-copy a
  trim — it drops frames when the cut isn't on a keyframe.
- Clips: center-crop to 9:16, scale to 1080×1920. Change canvas in
  `lib/media.py:vertical_crop_filter`; subtitle look in `tools/make_clips.py:SUB_STYLE`.
- Highlights: `find_highlights.py` is the automatic scorer; editorial selection (Claude
  writes `highlights.json` from `transcript.json`) gives better clips — rules in the skill.

## Dependencies

- System: `ffmpeg` + `ffprobe`; `espeak-ng` only for the demo.
- Python: `faster-whisper` (`pip install -r requirements.txt`). Whisper models download
  from Hugging Face on first run.

## Demo

`python examples/sample-demo/make_sample.py` builds a synthetic raw episode + ground-truth
`transcript.json` (offline), so select→cut→subtitle runs without a Whisper download.
Generated media (`*.mp4/*.wav/*.srt`) is gitignored; the demo's JSON artifacts are committed.
