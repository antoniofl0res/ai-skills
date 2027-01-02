---
name: video-lecture
description: >-
  Create narrated instructional video lecture packages and compiled 1080p MP4
  documentaries/explainers: scene-by-scene storyboards, timestamped scripts
  (.md), audio-synced subtitles (.srt), mastered voiceover audio (.wav), and
  three delivery modes — visual slide decks (Deck Mode), animated slide-deck
  MP4s (Animated Slide MP4 Mode), or compiled HD videos combining generated
  cinema stills and native 1080p Python data visualizations (Cinema MP4 Mode)
  — all driven by one unified lecture_studio.py CLI. Trigger whenever the user
  asks to create video lectures, instructional videos, narrated explainers,
  documentary-style explainers, course module lectures, or animated slide
  lectures.
---

# Video Lecture Studio

## Overview

End-to-end workflow and **single-CLI toolkit** (`scripts/lecture_studio.py`) for turning chapters, papers, Notebooks, lecture notes, structured data, or outlines into complete narrated video packages in three tiers:

- **Tier 1 — Deck Mode (default for fast lectures):** Timestamped script (`.md`), synchronized subtitles (`.srt`), mastered `48 kHz` stereo `-16.0 LUFS` voiceover (`.wav`), and a `16:9` visual deck (Google Slides, `.pptx`, `.pdf`, or interactive HTML). Use `master-audio` for spec-less WAV-folder mastering and `verify` (without `--mp4`) for Pre-Delivery QA.
- **Tier 2A — Animated Slide MP4 Mode:** All Tier 1 artifacts plus a broadcast-grade `1920×1080` animated slide-deck `.mp4` (`48 kHz` stereo `-16.0 LUFS` AAC and optional toggleable soft subtitles) driven by eight declarative JSON layouts ([references/spec_schema.md](references/spec_schema.md)) and optional Python/Matplotlib animations ([references/custom_scenes_example.py](references/custom_scenes_example.py)).
- **Tier 2B — Cinema MP4 Mode (documentary or non-slide-deck feel):** All Tier 1 artifacts plus a compiled `1080p @ 30 fps` H.264/AAC MP4 using `cinema_still` (subpixel inverse-affine Ken Burns + timed lower-third scrim overlay), `static_visual` (pixel-locked native `1920×1080` Python charts), and `motion_clip` (conformed video clips). Cinema and slide scenes can be mixed freely inside the same `lecture.json`.

### Script Architecture (1 CLI + 3 Internal Modules)

```text
video-lecture/scripts/
├── lecture_studio.py   # Sole CLI entrypoint (PEP 723 metadata, lazy visual imports)
├── audio_pipeline.py   # Internal: lexicon, TTS, two-pass -16 LUFS mastering, timing, SRT/MD & QA linters
├── gfx_engine.py       # Internal: Tier 2A declarative slide engine & uint8 Layer compositor
└── cinema_engine.py    # Internal: Tier 2B cinema_still/static_visual/motion_clip & hash cache keys
```

---

## Dependencies

- **`pdf`** *(when source material is `.pdf`)*: Extract text, formulas, tables, and reference figures before drafting the storyboard.
- **`docx`** *(when source material is `.docx`)*: Extract structured headings, syllabus metadata, and tables before drafting the storyboard.
- **`uv`** *(recommended runner)*: `lecture_studio.py` includes PEP 723 inline dependencies (`numpy`, `pillow`, `matplotlib`), so `uv run "$STUDIO" ...` resolves them automatically. Add `--with opencv-python-headless` for faster `cv2.warpAffine` Ken Burns on Tier 2B stills (never install GUI `opencv-python` on headless Linux; Pillow `AFFINE` `BICUBIC` fallback matches direction and framing identically).
- **System binaries:** `ffmpeg` and `ffprobe` on `PATH` (required for `synthesize`, `master-audio`, `render`, and `verify --mp4`; not needed for pure SRT/zero-leak QA).
- **TTS synthesis:** Built-in providers in `lecture_studio.py` (`gemini`, `openai`, `edge-tts`, or pre-recorded `wav-dir`), or external `text_to_speech:generate_speech` ingested via `--provider wav-dir` / `master-audio`.

---

## Workflow

### Step 1: Gather Source Material, Mode & Framing Lock

Read the source material thoroughly, then confirm unspecified essentials in one brief pass (or proceed with sensible defaults):

- **Tier / Format Mode:** Deck Mode vs. Animated Slide MP4 Mode vs. Cinema MP4 Mode (or mixed), and external `.srt`/soft subtitle track vs. burned-in captions (default to external `.srt` / toggleable soft subtitles for a clean `1080p` frame).
- **Language, locale & pacing:** Calibrate WPM to locale and genre (`~145-155 wpm` for brisk English lectures; `~125-135 wpm` for narrative/documentary or Romance languages such as `pt-BR`/`es`/`fr`).
- **Target duration & narrator voice:** Single consistent voice or two-speaker dialogue (tag scenes with `"speaker"` in `lecture.json`), plus register (warm lecturer, documentary narrator, executive briefing).
- **Visual theme:** Apply `my-professional-style` (or an active workspace style guide) if present, mapping its palette and editorial conventions into `meta.theme` and prose formatting; otherwise select `editorial-crimson`, `academic-slate`, `ocean-teal`, `forest-sage`, `monochrome-ink`, or a custom 6-key hex dictionary (`primary`, `secondary`, `header`, `muted`, `pale`, `tint`).
- **Reference-Frame & Perspective Lock:** Lock the focal subject, coordinate/index origin (e.g., `t=0`, baseline arm, or `G0` subject), and narrator perspective (first-person vs. third-person) before drafting so derived labels cannot drift from raw source indexing.
- **Scope:** Keep chapters/modules self-contained unless cross-episode callbacks are explicitly requested.

### Step 2: Design the Storyboard (`lecture.json`)

Organize into **4–14 focused scenes** (`S01`, `S02`, ...) grouped into 3–5 acts. See [references/spec_schema.md](references/spec_schema.md) for the complete unified schema:

- **Eight built-in slide layouts:** `cover`, `two_column`, `card_grid`, `table_callouts`, `process_flow`, `dag`, `code_walkthrough`, `takeaways`.
- **Three built-in Cinema layouts:** `cinema_still`, `static_visual`, `motion_clip`.
- **Custom data-driven animations (`--custom-scenes`):** Read [references/custom_scenes_example.py](references/custom_scenes_example.py) and pass `--custom-scenes "$WORK_DIR/custom_scenes.py"` to `validate-spec`, `preview`, and `render`.
- **Beats (`beats[]`):** 2–5 sequential speaking beats per scene with canonical `tts` (spoken prose) and `sub` (clean display/subtitle text). Aliases `tts_text` and `display_text` are accepted; raw `tts` text is never written into `.md` scripts.
- **Gate:** Run `validate-spec` before audio synthesis to check scene IDs, lexicon syntax, external asset paths/extensions (and strict `1920×1080` dimensions for `static_visual`), resolved fonts, and unsafe glyphs.

### Step 3: Dual-Text Contract & Voiceover Mastering (Audio-First)

Run audio synthesis and mastering **before** finalizing `.srt` and `.md` timestamps:

1. **Dual-Text Contract & Safe Lexicon (`meta.lexicon` / `--lexicon`):** Keep `tts` (plain spoken prose with numbers/abbreviations spelled out) separate from `sub` / `display_text`. Lexicon overrides are applied in a single non-chaining longest-match-first pass with Unicode NFC normalization, punctuation-safe `(?<!\w)...(?!\w)` boundaries (disabled for CJK), and case-sensitive defaults for short all-caps acronyms (`US`, `IT`, `R`, `AI`, `SQL`).
2. **Consistent Voice & Segments:** Use one consistent `voice`, `style_prompt`, and `language` per speaker; keep segments under ~5 minutes (~700 words) named cleanly by scene (`<scene_id>.wav`). `synthesize` warns whenever multiple TTS checkpoints/providers are used across scenes.
3. **Pronunciation Spot-Check:** Inspect newly generated WAVs containing proper nouns or technical terms directly via `view_file` before final muxing, and regenerate any clipped or mispronounced segment.
4. **Single-Pass-Safe `-16.0 LUFS` Mastering (`48 kHz` stereo):** `synthesize` (and spec-less `master-audio`) runs two-pass linear `ffmpeg loudnorm` once per scene *before* beat alignment, with automatic fallback to static measured gain + true-peak limiter (`alimiter=level=false`) for short clips (`< 3.0 s`) or non-linear cases. `render` detects `"mastered": true` in `audio_timings.json` and skips mux-time `loudnorm` to prevent double-normalization.
5. **Opt-In Guarded Timbre Matching (`--match-timbre`):** Off by default because phonetic sibilance can shift short-scene centroids. When enabled, applies `highshelf` EQ strictly within each `speaker` group on scenes with `>= 15 s` voiced speech, `±150 Hz` deadband, and `±2.0 dB` clamp **prior to** loudness normalization.

### Step 4: Produce Audio-Synced Script (`.md`) & Subtitles (`.srt`)

- **Audio-First Timing:** `synthesize` derives scene durations and RMS pause-snapped beat boundaries directly from mastered WAVs (with adaptive monotonic clamping and `0.55 s` lead-in / `0.85 s` tail pad).
- **Script (`.md`):** Clean display text (`display_text` fallback `sub`, never `tts`), metadata header (title, course, locale, actual duration), scene index table, and `[MM:SS]` narration timestamps.
- **Subtitles (`.srt`):** Valid UTF-8 `HH:MM:SS,mmm --> HH:MM:SS,mmm`, strictly monotonic and non-overlapping, wrapped to `<= 2` lines (`<= 58` chars/line and `<= 115` chars/cue for Latin/Cyrillic; `<= 22` chars/line and `<= 44` chars/cue for CJK).
- **Sync Discipline:** Whenever a partial audio rebuild shifts scene timings, regenerate and re-sync downstream `.srt`, `.md`, and any Drive copies.

### Step 5: Preview & Compile 1080p Video (Tiers 2A & 2B)

- **Mandatory Visual QA (`preview`):** Render `1920×1080` `<scene_id>_preview.png` frames for **all** slide and cinema scenes and visually inspect **every** preview PNG before running `render`. Re-preview edited scenes in seconds with `preview --scenes S05,S11`.
- **Uniform Lossless Encoding (`render`):**
  - All segments (`slide`, `cinema_still`, `static_visual`, `motion_clip`) share identical H.264/High@4.1/`yuv420p`/`bt709`/`setsar=1`/`timescale=fps*1000` parameters so `-f concat -c:v copy` is stream-safe.
  - Cumulative frame-count boundaries (`round(end_s * fps)`) keep video locked within `±0.5` frame of the master audio clock.
  - Content-hash segment caching (`segments/<sid>.mp4` + `<sid>.sha256`) skips unchanged scenes automatically on rebuilds (pass `--no-cache` to force).
  - Cinema stills use unified `dst -> src` inverse-affine subpixel Ken Burns (`cv2.WARP_INVERSE_MAP` / Pillow `AFFINE` `BICUBIC`), EXIF orientation, cover-fit pan clamping, and tight alpha-bbox lower-third scrims via `gfx_engine.Layer` (timed fade-out by default so captions don't collide).
  - Un-overlaid `static_visual` charts encode directly via `ffmpeg -loop 1 -frames:v` without rawvideo IPC overhead.
  - Default `--workers 1` protects 8 GB hosts (opt-in `--workers 2` or `3` for `transition="cut"`). Each worker uses its own `GraphicsEngine` instance and per-scene `logs/ffmpeg_<sid>.log`.
  - Final mux omits `-shortest` so soft `.srt` tracks never truncate closing audio or tail visuals.

---

## CLI Toolkit Quick Start (`scripts/lecture_studio.py`)

```bash
STUDIO="<SKILL_DIR>/scripts/lecture_studio.py"

# 1. Validate spec (slide + cinema), lexicon, external assets, and resolved fonts
uv run "$STUDIO" validate-spec \
  --spec "$WORK_DIR/lecture.json" \
  --output "$WORK_DIR/validation.json"

# 2. Apply lexicon, synthesize/ingest WAVs, master to -16 LUFS, align beats, write .srt + .md
uv run "$STUDIO" synthesize \
  --spec "$WORK_DIR/lecture.json" \
  --work-dir "$WORK_DIR" \
  --srt-out "$OUT_DIR/Module01_Lecture.srt" \
  --script-out "$OUT_DIR/Module01_Script.md" \
  --provider auto \
  --tempo 1.15 \
  --output "$WORK_DIR/audio_timings.json"

# (Tier 1 Deck Mode spec-less alternative: master & stitch a folder of WAVs)
uv run "$STUDIO" master-audio \
  --wav-dir "$WORK_DIR/raw_wavs" \
  --wav-out "$OUT_DIR/Module01_Master.wav" \
  --output "$WORK_DIR/master_report.json"

# 3. Render 1080p QA preview PNGs (inspect EVERY PNG visually before step 4!)
uv run "$STUDIO" preview \
  --spec "$WORK_DIR/lecture.json" \
  --timings "$WORK_DIR/audio_timings.json" \
  --preview-dir "$WORK_DIR/previews" \
  --output "$WORK_DIR/previews.json"

# 4. Render hash-cached 1080p MP4 (add --with opencv-python-headless for faster Cinema Ken Burns)
uv run "$STUDIO" render \
  --spec "$WORK_DIR/lecture.json" \
  --timings "$WORK_DIR/audio_timings.json" \
  --work-dir "$WORK_DIR" \
  --srt "$OUT_DIR/Module01_Lecture.srt" \
  --mp4-out "$OUT_DIR/Module01_Lecture.mp4" \
  --fps 30 --crf 18 --threads 2 --workers 1 \
  --output "$WORK_DIR/render_report.json"

# 5. Unified Pre-Delivery QA Gate (omit --mp4 for Tier 1 Deck Mode)
uv run "$STUDIO" verify \
  --srt "$OUT_DIR/Module01_Lecture.srt" \
  --script "$OUT_DIR/Module01_Script.md" \
  --spec "$WORK_DIR/lecture.json" \
  --timings "$WORK_DIR/audio_timings.json" \
  --mp4 "$OUT_DIR/Module01_Lecture.mp4" \
  --sample-dir "$WORK_DIR/verify_frames" \
  --sample-count 4 \
  --output "$WORK_DIR/verify_report.json"
```

### Subcommand Reference

| Subcommand | Required Flags | Key Optional Flags | Purpose |
| :--- | :--- | :--- | :--- |
| `validate-spec` | `--spec`, `--output` | `--custom-scenes`, `--lexicon` | Validate slide + cinema scenes, lexicon, asset paths/dimensions, fonts, unsafe glyphs. |
| `synthesize` | `--spec`, `--work-dir`, `--srt-out`, `--script-out`, `--output` | `--provider`, `--wav-dir`, `--voice`, `--tempo`, `--lexicon`, `--match-timbre` | Lexicon-safe TTS/ingest, `-16 LUFS` stereo mastering, pause-snapped timing, `.srt`/`.md`. |
| `master-audio` | `--wav-dir`, `--wav-out`, `--output` | `--speakers-json`, `--match-timbre`, `--lead-in`, `--tail-pad` | Spec-less Tier 1 WAV mastering and stitching. |
| `preview` | `--spec`, `--timings`, `--preview-dir`, `--output` | `--scenes`, `--custom-scenes` | Render `1920×1080` QA preview PNGs for slide and cinema scenes. |
| `render` | `--spec`, `--timings`, `--work-dir`, `--srt`, `--mp4-out`, `--output` | `--custom-scenes`, `--fps`, `--crf`, `--threads`, `--workers`, `--transition`, `--no-cache`, `--no-soft-subs` | Hash-cached segment encode + uniform lossless concat + AAC/soft-sub mux. |
| `verify` | `--srt`, `--output` | `--mp4`, `--script`, `--spec`, `--timings`, `--lexicon`, `--sample-dir`, `--sample-count`, `--allow-no-soft-subs` | Unified QA gate: SRT lint, zero-leak scan, `<= 1.0 LU` spread, `ffprobe` sync & frame extraction. |

---

## Rate Limiting & TTS Fallback Chain

`audio_pipeline.py` enforces cross-process rate limiting via `time.monotonic()` and a lockfile in the system temporary directory:

- **`gemini` (`GEMINI_API_KEY`, `0.5 req/s`):** Sends keys via the `x-goog-api-key` header (never URL query strings). Retries transient `5xx` and burst `429` responses with exponential backoff. On quota exhaustion, rotates across `gemini-2.5-flash-preview-tts` → `gemini-3.1-flash-tts-preview` → `gemini-3.8-flash-tts` → `gemini-3.8-flash-lite-tts` and emits a warning if multiple checkpoints were mixed.
- **`openai` (`OPENAI_API_KEY`, `1.0 req/s`):** Calls `/v1/audio/speech` (`gpt-4o-mini-tts`) with exponential backoff.
- **`edge-tts` (`1.0 req/s`):** Uses local `edge-tts` CLI if installed.
- **`wav-dir`:** Ingests pre-recorded `<scene_id>.wav` files with zero network calls.
- **Voice consistency rule:** Never mix two *different* TTS providers across scenes of the same lecture without asking the user.

---

## Pre-Delivery QA Gate & Pitfalls

1. **Cross-Layer Invariant Sweep:** Programmatically check that domain-specific derived labels, index origins, counts, and nomenclature match source data identically across narration, overlays, charts, `.srt`, and `.md`.
2. **Zero-Leak & Strict SRT Lint (`verify`):** Flags SSML/TTS control markup, leaked phonetic overrides (skipping short common lowercase words unless `leak_check: true`), malformed/overlapping timestamps, `> 2` lines, and Latin (`58/115`) / CJK (`22/44`) bounds.
3. **Visual Frame Audit:** Visually inspect every `<scene_id>_preview.png` before full video encoding, plus 2–4 decoded frames extracted directly from the final `.mp4` via `verify`.
4. **Audio Consistency & Stream Verification (`verify`):** Confirm integrated loudness spread is `<= 1.0 LU` around `-16.0 LUFS` (short clips `< 3.0 s` reported as warnings), verify proper-noun pronunciation on regenerated scenes, and confirm `av_delta_s < 0.35 s`. Never report ready from exit code `0` alone.

### FFmpeg & Memory Pitfalls
- **Never pipe FFmpeg `stderr` to an unread `PIPE` alongside `stdin`:** Writing raw frames while `stderr=subprocess.PIPE` is unread deadlocks FFmpeg. All encoders redirect stderr to per-scene `logs/ffmpeg_<sid>.log` and handle `BrokenPipeError` cleanly.
- **Protect 8 GB hosts:** Keep layers in `uint8`, default `--workers 1`, keep `-threads 2 -rc-lookahead 12`, and call `gc.collect()` per scene.
- **Never use `ffmpeg zoompan` on stills:** Integer crop quantization causes big-screen shimmer; use `cinema_still` subpixel Ken Burns instead.
