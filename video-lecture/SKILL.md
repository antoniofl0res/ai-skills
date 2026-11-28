---
name: video-lecture
description: >-
  Create narrated, animated 1080p instructional video lectures (.mp4) with
  synchronized subtitles (.srt) and timestamped instructor scripts (.md) from
  Markdown, text, PDF, DOCX, or topic outlines. Combines multi-provider TTS
  synthesis with RMS pause-snapped beat timing, declarative slide layouts plus
  pluggable Python/Matplotlib animations, mandatory visual QA previews, low-RAM
  FFmpeg per-scene encoding, loudness normalization, and external stream
  verification. Trigger whenever the user asks to create a video lecture,
  instructional video, narrated explainer video, course module video, or
  animated slide lecture.
---

# Video Lecture Studio

## Overview

End-to-end workflow and CLI toolkit for turning chapters, lecture notes, handouts, or outlines into broadcast-grade `1920×1080` animated instructional videos (`.mp4` with `48 kHz` stereo `-16 LUFS` AAC audio and toggleable soft subtitles), standalone UTF-8 `.srt` subtitle files, and timestamped `.md` instructor scripts.

The workflow is structured around five sequential gates so visual defects, missing font glyphs, quota limits, and audio/video drift are caught before final encoding:

1. **Clarify & Storyboard:** Confirm language, target duration, visual register/theme, and narrator voice (if unspecified), then author a structured JSON lecture specification (`scenes[]` + `beats[]`).
2. **Validate Spec (`validate-spec`):** Verify scene layouts, beat counts, resolved cross-platform fonts, and glyph compatibility.
3. **Synthesize & Align (`synthesize`):** Generate cached per-scene voiceover WAVs, apply pitch-preserving tempo polish, snap sub-scene beat boundaries to natural RMS silence valleys, and export `.srt` + timestamped `.md` script + `audio_timings.json`.
4. **Preview & Visual QA (`preview`):** Render one settled `1080p` PNG per scene in seconds, inspect **every** preview image visually to fix any text clipping, overlap, or glyph box, and re-preview edited scenes before video encoding.
5. **Render & Verify (`render` + `verify`):** Encode low-RAM per-scene H.264 segments with crossfades, concatenate losslessly, mux normalized audio and soft subtitles, and verify output streams and decoded sample frames on disk via `ffprobe`/`ffmpeg`.

---

## Dependencies

- **`pdf`** *(when source material is `.pdf`)*: Use the `pdf` skill to extract text, formulas, tables, and reference figures before drafting the lecture storyboard.
- **`docx`** *(when source material is `.docx`)*: Use the `docx` skill to extract structured headings, syllabus metadata, and tables before drafting the storyboard.
- **`uv`** *(recommended runner)*: Run `uv run --with numpy --with pillow --with matplotlib <skill-dir>/scripts/lecture_studio.py ...` (or `python` if `numpy`, `Pillow`, and `matplotlib` are already in the active environment).
- **System binaries:** `ffmpeg` and `ffprobe` on `PATH`.

---

## Quick Start

Locate `scripts/lecture_studio.py` inside this skill folder (`SKILL_DIR`), stage temporary build artifacts in a scratch directory (`WORK_DIR`), and place final `.mp4`, `.srt`, and `.md` deliverables in the user's target output directory (`OUT_DIR`):

```bash
STUDIO="<SKILL_DIR>/scripts/lecture_studio.py"

# 1. Validate lecture JSON spec and resolved system fonts
uv run "$STUDIO" validate-spec \
  --spec "$WORK_DIR/lecture.json" \
  --output "$WORK_DIR/validation.json"

# 2. Synthesize cached voiceover, snap beat timings, and write .srt + .md script
uv run "$STUDIO" synthesize \
  --spec "$WORK_DIR/lecture.json" \
  --work-dir "$WORK_DIR" \
  --srt-out "$OUT_DIR/Module01_Lecture.srt" \
  --script-out "$OUT_DIR/Module01_Script.md" \
  --provider auto \
  --tempo 1.15 \
  --output "$WORK_DIR/audio_timings.json"

# 3. Render 1080p QA preview PNGs (inspect EVERY PNG visually before step 4!)
uv run "$STUDIO" preview \
  --spec "$WORK_DIR/lecture.json" \
  --timings "$WORK_DIR/audio_timings.json" \
  --preview-dir "$WORK_DIR/previews" \
  --output "$WORK_DIR/previews.json"

# 4. Render full 1080p 30fps MP4 (low-RAM per-scene segments + lossless mux)
uv run "$STUDIO" render \
  --spec "$WORK_DIR/lecture.json" \
  --timings "$WORK_DIR/audio_timings.json" \
  --work-dir "$WORK_DIR" \
  --srt "$OUT_DIR/Module01_Lecture.srt" \
  --mp4-out "$OUT_DIR/Module01_Lecture.mp4" \
  --fps 30 --crf 18 --threads 2 \
  --output "$WORK_DIR/render_report.json"

# 5. External verification (ffprobe streams, A/V sync delta, SRT cues, decoded frames)
uv run "$STUDIO" verify \
  --mp4 "$OUT_DIR/Module01_Lecture.mp4" \
  --srt "$OUT_DIR/Module01_Lecture.srt" \
  --sample-dir "$WORK_DIR/verify_frames" \
  --sample-count 4 \
  --output "$WORK_DIR/verify_report.json"
```

---

## Authoring the Storyboard & Visual Scenes

- **Progressive disclosure:** Read [references/spec_schema.md](references/spec_schema.md) for the complete JSON schema and all **eight built-in declarative `visual_type` layouts**:
  - `cover` — Title card with eyebrow pill, lead summary, objective box, and optional multi-act roadmap rail.
  - `two_column` — Paired left/right comparison tracks with beat-synced rows.
  - `card_grid` — `2×2`, `1×3`, or `2×3` structured topic cards + optional bottom synthesis banner.
  - `table_callouts` — Clean header/striped summary table paired with beat-synced callout cards.
  - `process_flow` — Numbered sequential step cards connected by directional arrows + optional side summary card.
  - `dag` — Node-and-arrow causal/network graph with normalized coordinates, double-bordered conditioned nodes, solid/dashed arrows, and bottom banner.
  - `code_walkthrough` — Syntax-styled code block with beat-synced moving highlight bands + console output and estimator comparison bars.
  - `takeaways` — Numbered key-takeaway stack + practice exercises / recommended reading cards.
- **Custom data-driven animations (`--custom-scenes`):** Whenever a scene benefits from live data plots, progressive scatter/regression lines, epidemic trajectories, or live Monte Carlo histograms, read [references/custom_scenes_example.py](references/custom_scenes_example.py) and pass `--custom-scenes "$WORK_DIR/custom_scenes.py"` to `validate-spec`, `preview`, and `render`.
- **Built-in color themes (`meta.theme`):** `editorial-crimson`, `academic-slate`, `ocean-teal`, `forest-sage`, `monochrome-ink`, or a custom 6-key hex dictionary (`primary`, `secondary`, `header`, `muted`, `pale`, `tint`). If the user has a workspace style skill/guide, map its palette and editorial conventions into `meta.theme` and prose formatting.
- **Script & narration craft:**
  - Separate spoken `tts` text (spell out abbreviations or math symbols naturally for speech) from concise on-screen `sub` subtitle cues (`≤ 115` chars per beat).
  - Keep chapters/modules self-contained unless the user explicitly asks for cross-episode callbacks.

---

## Utility Scripts (`scripts/lecture_studio.py`)

All subcommands write structured JSON results to `--output` rather than dumping large payloads to stdout:

| Subcommand | Required Flags | Optional Flags | Output File Contents |
| :--- | :--- | :--- | :--- |
| `validate-spec` | `--spec`, `--output` | `--custom-scenes` | Scene/beat counts, resolved OS font paths, schema errors, glyph warnings. |
| `synthesize` | `--spec`, `--work-dir`, `--srt-out`, `--script-out`, `--output` | `--provider`, `--wav-dir`, `--voice`, `--tempo` | Total duration, cue count, master WAV path, pause-snapped `scenes[].beats[]` timestamps. |
| `preview` | `--spec`, `--timings`, `--preview-dir`, `--output` | `--scenes`, `--custom-scenes` | Paths to rendered `1920×1080` `<scene_id>_preview.png` files for visual QA. |
| `render` | `--spec`, `--timings`, `--work-dir`, `--srt`, `--mp4-out`, `--output` | `--custom-scenes`, `--fps`, `--crf`, `--threads` | Final MP4 path, byte size, total frames written, duration, elapsed encode time. |
| `verify` | `--mp4`, `--srt`, `--sample-dir`, `--sample-count`, `--output` | — | `passed` boolean, `ffprobe` codec/resolution/sample-rate metadata, `av_delta_s`, decoded sample PNG paths. |

---

## Rate Limiting & TTS Fallback Chain

`lecture_studio.py` enforces cross-process rate limiting via `time.monotonic()` and a lockfile in the system temporary directory:

- **`gemini` (`GEMINI_API_KEY`, `0.5 req/s`):** Retries transient `5xx` and burst `429` responses with exponential backoff (`2^attempt` s). On daily/model quota exhaustion (`RateLimitError`), automatically rotates across `gemini-2.5-flash-preview-tts` → `gemini-3.1-flash-tts-preview` → `gemini-3.8-flash-tts` → `gemini-3.8-flash-lite-tts` while keeping the identical prebuilt voice (`Aoede`, `Kore`, `Puck`, `Charon`, etc.), normalizing both raw `audio/L16` PCM and `audio/wav` containers to `24 kHz` mono PCM.
- **`openai` (`OPENAI_API_KEY`, `1.0 req/s`):** Calls `/v1/audio/speech` (`gpt-4o-mini-tts`) with exponential backoff.
- **`edge-tts` (`1.0 req/s`):** Uses local `edge-tts` CLI if installed.
- **`wav-dir`:** Ingests pre-recorded `<scene_id>.wav` files with zero network calls.
- **Voice consistency rule:** Cached `<scene_id>.wav` files in `--work-dir/audio/` allow safe resumption on interruption. Never mix two *different* TTS providers across scenes of the same lecture without asking the user.

---

## Common Mistakes to Avoid

1. **Skipping visual QA before full video encode:** Always run `preview` and inspect **every** `<scene_id>_preview.png` visually via your file/image viewer tool before running `render`. Fix overlapping Matplotlib legends, clipped axis titles, or crowded cards and re-run `preview --scenes S05,S11` in seconds rather than re-encoding a 15-minute video.
2. **Piping FFmpeg `stderr` to an unread pipe alongside `stdin`:** On Windows and POSIX systems with small pipe buffers (`4 KB`), writing raw video frames to `stdin` while `stderr=subprocess.PIPE` is unread deadlocks FFmpeg mid-render. `lecture_studio.py` redirects FFmpeg `stderr` to `ffmpeg_render.log` — preserve this pattern if extending the renderer.
3. **High-RAM float32 frame buffers on constrained machines:** Storing dozens of `1920×1080` RGBA frames as `float32` alongside multi-threaded x264 lookahead buffers can exceed 8 GB RAM. Keep layers in compact `uint8`, call `gc.collect()` per scene, and retain `-threads 2 -rc-lookahead 12` on memory-constrained hosts.
4. **Reporting completion without external verification:** Never claim the video is ready from exit code `0` alone. Always run `verify` and inspect at least 2–4 decoded frames extracted directly from the final `.mp4` alongside `av_delta_s` (`< 0.35 s`).
