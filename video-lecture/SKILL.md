---
name: video-lecture
description: >-
  Create narrated instructional video lecture packages and compiled 1080p MP4
  documentaries/explainers: scene-by-scene storyboards, timestamped scripts
  (.md), audio-synced subtitles (.srt), mastered voiceover audio (.wav), and
  three delivery modes — visual slide decks (Deck Mode), animated slide-deck
  MP4s via the bundled lecture_studio.py CLI (Animated Slide MP4 Mode), or
  compiled HD videos combining generated cinema stills and native 1080p Python
  data visualizations (Cinema MP4 Mode). Trigger whenever the user asks to
  create video lectures, instructional videos, narrated explainers,
  documentary-style explainers, course module lectures, or animated slide
  lectures.
---

# Video Lecture Studio

## Overview

End-to-end workflow and CLI toolkit for turning chapters, papers, Notebooks, lecture notes, structured data, or outlines into complete narrated video packages in three tiers:

- **Tier 1 — Deck Mode (default for fast lectures):** Timestamped script (`.md`), synchronized subtitles (`.srt`), mastered voiceover (`.wav`), and a `16:9` visual deck (Google Slides, `.pptx`, `.pdf`, or interactive HTML).
- **Tier 2A — Animated Slide MP4 Mode (`scripts/lecture_studio.py`):** All Tier 1 artifacts plus a broadcast-grade `1920×1080` animated slide-deck `.mp4` (`48 kHz` stereo `-16.0 LUFS` AAC and toggleable soft subtitles), driven by declarative JSON specs ([references/spec_schema.md](references/spec_schema.md)) and optional Python/Matplotlib animations ([references/custom_scenes_example.py](references/custom_scenes_example.py)) with RMS pause-snapped beat alignment, mandatory visual QA previews, low-RAM FFmpeg encoding, and `ffprobe` stream verification.
- **Tier 2B — Cinema MP4 Mode (documentary or non-slide-deck feel):** All Tier 1 artifacts plus a compiled `1080p @ 30 fps` H.264/AAC MP4 alternating generated cinema stills (subpixel Ken Burns + lower-third scrim overlays) and pixel-locked native `1920×1080` Python data visualizations (or short generated motion clips).

---

## Dependencies

- **`pdf`** *(when source material is `.pdf`)*: Use the `pdf` skill to extract text, formulas, tables, and reference figures before drafting the storyboard.
- **`docx`** *(when source material is `.docx`)*: Use the `docx` skill to extract structured headings, syllabus metadata, and tables before drafting the storyboard.
- **`uv`** *(recommended runner for Animated Slide MP4 Mode)*: Run `uv run --with numpy --with pillow --with matplotlib <SKILL_DIR>/scripts/lecture_studio.py ...` (or `python` if `numpy`, `Pillow`, and `matplotlib` are already in the active environment).
- **Cinema MP4 image motion:** `opencv-python` (`cv2`) for floating-point subpixel Ken Burns (`cv2.warpAffine`), falling back to `Pillow` (`Image.transform(..., AFFINE, BICUBIC)`) if `cv2` is unavailable.
- **System binaries:** `ffmpeg` and `ffprobe` on `PATH`.
- **TTS synthesis:** `text_to_speech:generate_speech` (general audio-first workflow) or the built-in multi-provider fallback chain in `scripts/lecture_studio.py` (`gemini`, `openai`, `edge-tts`, or pre-recorded `wav-dir`).

---

## Workflow

### Step 1: Gather Source Material, Mode & Framing Lock

Read the source material thoroughly, then confirm unspecified essentials in one brief pass (or proceed with sensible defaults):

- **Tier / Format Mode:** Deck Mode vs. Animated Slide MP4 Mode (`lecture_studio.py`) vs. Cinema MP4 Mode, and external `.srt`/soft subtitle track vs. burned-in captions (default to external `.srt` / toggleable soft subtitles for a clean `1080p` frame).
- **Language, locale & pacing:** Calibrate WPM to locale and genre (`~145-155 wpm` for brisk English lectures; `~125-135 wpm` for narrative/documentary or Romance languages such as `pt-BR`/`es`/`fr`).
- **Target duration & narrator voice:** Single consistent voice or two-speaker dialogue, plus register (warm lecturer, documentary narrator, executive briefing).
- **Visual theme:** Apply `my-professional-style` (or an active workspace style guide) if present, mapping its palette and editorial conventions into `meta.theme` and prose formatting; otherwise select `editorial-crimson`, `academic-slate`, `ocean-teal`, `forest-sage`, `monochrome-ink`, or a custom 6-key hex dictionary (`primary`, `secondary`, `header`, `muted`, `pale`, `tint`).
- **Reference-Frame & Perspective Lock:** Before drafting, lock the focal subject, coordinate/index origin (e.g., `t=0`, baseline arm, or `G0` subject), and narrator perspective (first-person vs. third-person) so derived labels cannot drift from raw source indexing.
- **Scope:** Keep chapters/modules self-contained unless the user explicitly asks for cross-episode callbacks.

### Step 2: Design the Storyboard (Scene & Beat Architecture)

Organize into **4–14 focused scenes** (`S01`, `S02`, ...) grouped into 3–5 acts. Each scene specifies:

- Scene ID, Act, short uppercase eyebrow tag, and concise active-voice title.
- **Visual asset type:**
  - **Deck / Animated Slide Declarative Layout** — see [references/spec_schema.md](references/spec_schema.md) for the complete JSON schema and all **eight built-in `visual_type` layouts**:
    - `cover` — Title card with eyebrow pill, lead summary, objective box, and optional multi-act roadmap rail.
    - `two_column` — Paired left/right comparison tracks with beat-synced rows.
    - `card_grid` — `2×2`, `1×3`, or `2×3` structured topic cards + optional bottom synthesis banner.
    - `table_callouts` — Clean header/striped summary table paired with beat-synced callout cards.
    - `process_flow` — Numbered sequential step cards connected by directional arrows + optional side summary card.
    - `dag` — Node-and-arrow causal/network graph with normalized coordinates, double-bordered conditioned nodes, solid/dashed arrows, and bottom banner.
    - `code_walkthrough` — Syntax-styled code block with beat-synced moving highlight bands + console output and estimator comparison bars.
    - `takeaways` — Numbered key-takeaway stack + practice exercises / recommended reading cards.
  - **Custom data-driven animations (`--custom-scenes`)** — Whenever a scene benefits from live data plots, progressive scatter/regression lines, epidemic trajectories, or live Monte Carlo histograms, read [references/custom_scenes_example.py](references/custom_scenes_example.py) and pass `--custom-scenes "$WORK_DIR/custom_scenes.py"` to `validate-spec`, `preview`, and `render`.
  - **Cinema Asset (Cinema MP4 Mode)** — Generated Nano still with lower-third scrim overlay, native `1920×1080` Python chart/map/timeline, or short generated motion clip.
- **Beats (`beats[]`):** 2–5 sequential speaking beats per scene with `display_text` (or `sub` in `lecture.json`), `tts_text` (or `tts` in `lecture.json`), and `visual_cue`.
- **Animated Slide CLI gate:** Run `validate-spec` before audio synthesis to catch schema errors, invalid scene IDs, missing font paths, and unsafe glyphs early.

### Step 3: Dual-Text Contract & Voiceover Mastering (Audio-First)

Run audio synthesis **before** finalizing `.srt` and `.md` timestamps (via `text_to_speech:generate_speech` or `lecture_studio.py synthesize`):

1. **Dual-Text Contract & Pronunciation Lexicon:** Maintain `display_text` / `sub` (clean spelling for `.srt`, `.md`, and visuals) separately from `tts_text` / `tts` (plain spoken prose with numbers, abbreviations, and math symbols spelled out, plus a per-project pronunciation lexicon applied using word-boundary regex `\b...\b` for proper nouns, foreign names, or stress overrides). Never let phonetic overrides leak into `.srt`, `.md`, or overlays.
2. **Consistent Voice & Segments:** Use one consistent `voice`, `style`, and `language_code` per speaker, keeping segments under ~5 minutes (~700 words) named cleanly by scene (e.g., `scene_01_intro.wav` or `<scene_id>.wav`). Never mix two *different* TTS providers across scenes of the same lecture without asking the user.
3. **Pronunciation Spot-Check:** Inspect newly generated WAVs containing proper nouns or technical terms directly via `view_file` before mastering or muxing, and regenerate any clipped or mispronounced segment.
4. **Cross-Scene Audio Mastering:** When stitching 2+ segments, normalize loudness to **`-16.0 LUFS`** (`ffmpeg loudnorm`, two-pass or measured gain + limiter on short clips). For **2+ segments by the same speaker**, apply gentle spectral-tilt EQ toward that speaker's median spectral centroid to prevent scene-to-scene timbre drift. Never match centroids across different speakers in two-speaker dialogues.

### Step 4: Produce Audio-Synced Script (`.md`) & Subtitles (`.srt`)

- **Audio-First Timing:** Derive scene start/end timestamps and `.srt` cues directly from actual mastered WAV durations (adding ~1.0–1.5 s scene breathing room; in Animated Slide MP4 Mode, `lecture_studio.py synthesize` automatically snaps sub-scene beat boundaries to natural RMS silence valleys and exports `audio_timings.json`). Use word-count estimates only for script-only deliverables with no audio.
- **Script (`.md`):** Include metadata header (title, source, locale, actual duration), scene index table (`Scene | Start | End | Duration | Topic | Visuals`), and timestamped narration (`[MM:SS]`).
- **Subtitles (`.srt`):** Valid UTF-8 `HH:MM:SS,mmm --> HH:MM:SS,mmm`, monotonically increasing, non-overlapping cues wrapped to at most 2 lines (`<= 58` chars/line and `<= 115` chars/cue for Latin/Cyrillic scripts; `<= 22` chars/line for CJK).
- **Sync Discipline:** Whenever a partial audio rebuild shifts scene timings, regenerate and re-sync downstream `.srt` and `.md` copies (including any Drive uploads).

### Step 5: Build Visual Companion or Compile 1080p Video

- **Deck Mode (Tier 1):** Deliver uncluttered `16:9` slides (Google Slides, `.pptx`, `.pdf`, or interactive HTML) grounded strictly in source data with clean charts and tables.
- **Animated Slide MP4 Mode (Tier 2A):** Run `preview` first and visually inspect **every** `<scene_id>_preview.png` to fix any text clipping, overlap, or glyph box (re-previewing edited scenes with `preview --scenes S05,S11` in seconds) before running `render` and `verify`.
- **Cinema MP4 Mode (Tier 2B — `1920×1080 @ 30 fps`, H.264/AAC `48 kHz`):**
  - **Still-Image Motion (Anti-Flicker):** Never use `ffmpeg zoompan` on stills (integer crop quantization causes big-screen shimmer). Use `30 fps` floating-point subpixel affine Ken Burns via OpenCV `cv2.warpAffine` (`INTER_CUBIC`), falling back to Pillow `Image.transform(..., AFFINE, BICUBIC)` if `cv2` is unavailable. Preserve native motion for generated video clips.
  - **Data Visualizations:** Render Python charts/maps/diagrams at pixel-locked native `1920×1080` (`dpi=100`, `19.2 × 10.8 in`) at `30 fps` with zero pan/zoom.
  - **Fast & Incremental Rendering:** Confine lower-third scrim alpha-blending to the overlay band (e.g., `y >= 600`), encode with `-preset veryfast -crf 19`, parallelize scene rendering (`ThreadPoolExecutor(max_workers=3)`), and cache unchanged scene `.mp4` clips so targeted audio/visual patches only re-render affected scenes.

---

## CLI Toolkit Quick Start (Animated Slide MP4 Mode)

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

### Utility Subcommands (`scripts/lecture_studio.py`)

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

## Pre-Delivery QA Gate & Common Mistakes

Before presenting final deliverables, verify all four gates:

1. **Cross-Layer Invariant Sweep:** Programmatically check that all derived labels, index origins, counts, and nomenclature match the source data identically across narration, overlays, charts, `.srt`, and `.md`.
2. **Zero-Leak & SRT Lint:** Confirm zero phonetic override tokens or unintended symbols leaked into `.srt`, `.md`, or overlays, and verify SRT monotonicity, non-overlap, and line-length bounds.
3. **Visual Frame Audit:** Inspect key charts, **every** `<scene_id>_preview.png` (in Animated Slide MP4 Mode, before full video encoding), and composited or decoded frames extracted from the final `.mp4` (at least 2–4 frames) via `view_file` to catch clipped margins, overlapping labels, glyph boxes, or illegible scrim contrast.
4. **Audio Consistency & Stream Verification:** Confirm integrated loudness spread across scenes is tight (`<= 1.0 LU` around `-16.0 LUFS`) and verify proper-noun pronunciation on regenerated scenes. Never claim a video is ready from exit code `0` alone: run `verify` (or `ffprobe`) to confirm valid streams and tight A/V sync (`av_delta_s < 0.35 s`).

### FFmpeg & Memory Pitfalls to Avoid

- **Piping FFmpeg `stderr` to an unread pipe alongside `stdin`:** On Windows and POSIX systems with small pipe buffers (`4 KB`), writing raw video frames to `stdin` while `stderr=subprocess.PIPE` is unread deadlocks FFmpeg mid-render. `lecture_studio.py` redirects FFmpeg `stderr` to `ffmpeg_render.log` — preserve this pattern if extending the renderer.
- **High-RAM `float32` frame buffers on constrained machines:** Storing dozens of `1920×1080` RGBA frames as `float32` alongside multi-threaded x264 lookahead buffers can exceed 8 GB RAM. Keep layers in compact `uint8`, call `gc.collect()` per scene, and retain `-threads 2 -rc-lookahead 12` on memory-constrained hosts.
