# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "numpy",
#   "pillow",
#   "matplotlib",
# ]
# ///
"""Unified single-CLI toolkit for producing narrated 1080p video lectures.

Supports all three tiers through one entrypoint backed by internal modules:
  - audio_pipeline.py  Lexicon, TTS providers, two-pass -16 LUFS mastering,
                       opt-in guarded timbre EQ, monotonic timing, SRT/MD & QA
  - gfx_engine.py      Tier 2A declarative slide layouts & custom animations
  - cinema_engine.py   Tier 2B cinema_still, static_visual & motion_clip engine

Subcommands:
  validate-spec   Validate JSON spec (slide + cinema), lexicon, assets & fonts
  synthesize      Lexicon + TTS + -16 LUFS master + beat align + .srt & .md
  master-audio    Spec-less Tier 1 WAV-folder mastering + stitching
  preview         Render 1080p QA preview PNGs (slide + cinema scenes)
  render          Hash-cached low-RAM 1080p H.264 MP4 + concat + mux
  verify          Unified Pre-Delivery QA Gate (SRT, zero-leak, LUFS, MP4)
"""

from __future__ import annotations

import argparse
import gc
import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audio_pipeline import (
    MASTER_SAMPLE_RATE,
    RateLimitError,
    TARGET_LUFS,
    apply_lexicon,
    check_loudness_spread,
    check_zero_leak,
    ensure_utf8_stdio,
    escape_concat_path,
    find_pause_boundaries,
    get_beat_display_text,
    get_beat_sub_text,
    get_beat_tts_text,
    lint_srt,
    load_lexicon,
    load_pcm_int16,
    load_pcm_mono,
    master_scene_wav,
    normalize_any_audio_to_wav,
    prepare_scene_audio_wav,
    require_ffmpeg,
    resolve_tts_provider,
    run_cmd,
    save_wav,
    split_sub_cues,
    compute_timbre_eq_gains,
    validate_scene_id,
    write_json_output,
    write_script_md,
    write_srt,
)


# ==============================================================================
# Shared Helpers (Lazy Visual Imports & Spec Overlay Extraction)
# ==============================================================================
def _load_visual_engines():
    """Import visual engines lazily so audio-only subcommands stay lightweight."""
    import numpy as np  # noqa: F401
    from PIL import Image  # noqa: F401
    import gfx_engine
    import cinema_engine
    return gfx_engine, cinema_engine


def _merge_scene_with_spec(sm: dict, spec_by_id: dict[str, dict]) -> dict:
    merged = dict(sm)
    src = spec_by_id.get(sm.get("id"))
    if src:
        merged["layout"] = src.get("layout", {})
        merged["visual_type"] = src["visual_type"]
        merged["title"] = src["title"]
        merged["section_tag"] = src.get("section_tag", "")
        merged["act"] = src.get("act", merged.get("act", 1))
    return merged


def _dispatch_slide_scene(sm: dict, idx: int, total: int, engine, custom_builders: dict):
    vtype = sm["visual_type"]
    if vtype in custom_builders:
        return custom_builders[vtype](sm, idx, total, engine)
    builtins = engine.get_builtin_builders()
    if vtype not in builtins:
        raise ValueError(f"Unknown slide visual_type '{vtype}' in scene {sm.get('id')}.")
    return builtins[vtype](sm, idx, total)


def _render_slide_frame(base, layers: list, t: float):
    canvas = base.copy()
    for lyr in layers:
        lyr.composite_into(canvas, t)
    return canvas


def _scene_state_key(layers: list, t: float):
    key = []
    for lyr in layers:
        if hasattr(lyr, "frames"):
            if t < lyr.start_t:
                key.append(-1)
            elif t < lyr.start_t + lyr.fade_in:
                return None
            else:
                prog = max(0.0, min(1.0, (t - lyr.start_t) / (lyr.anim_end_t - lyr.start_t)))
                key.append(min(len(lyr.frames) - 1, int(round(prog * (len(lyr.frames) - 1)))))
        else:
            if getattr(lyr, "empty", False):
                continue
            if t < lyr.start_t:
                key.append(0)
            elif t < lyr.start_t + lyr.dur:
                return None
            elif lyr.end_t is not None and t >= lyr.end_t:
                if t < lyr.end_t + lyr.end_dur:
                    return None
                key.append(2)
            else:
                key.append(1)
    return tuple(key)


def _collect_overlay_texts(spec: dict) -> str:
    """Gather all display/overlay strings from spec while excluding spoken TTS fields."""
    chunks: list[str] = []
    meta = spec.get("meta") or {}
    for k in ("course", "title", "subtitle", "institution", "module"):
        if meta.get(k):
            chunks.append(str(meta[k]))

    def _walk(obj):
        if isinstance(obj, str):
            chunks.append(obj)
        elif isinstance(obj, list):
            for it in obj:
                _walk(it)
        elif isinstance(obj, dict):
            for k, v in obj.items():
                if k in ("tts", "tts_text", "image", "still_path", "chart_path", "clip", "clip_path"):
                    continue
                _walk(v)

    for sc in spec.get("scenes", []):
        for k in ("section_tag", "title"):
            if sc.get(k):
                chunks.append(str(sc[k]))
        _walk(sc.get("layout", {}))
    return "\n".join(chunks)


def _extract_last_frame_rgb(mp4_path: Path):
    """Decode the final frame of a cached segment MP4 for crossfade continuity."""
    import numpy as np
    from PIL import Image
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        tmp_png = Path(tf.name)
    try:
        res = run_cmd(
            ["ffmpeg", "-y", "-loglevel", "error", "-sseof", "-0.1", "-i", str(mp4_path), "-update", "1", "-frames:v", "1", str(tmp_png)],
            capture_output=True, text=True,
        )
        if res.returncode != 0 or not tmp_png.exists() or tmp_png.stat().st_size == 0:
            return None
        return np.array(Image.open(tmp_png).convert("RGB"), dtype=np.uint8, copy=True)
    finally:
        tmp_png.unlink(missing_ok=True)


# ==============================================================================
# Subcommand 1: validate-spec
# ==============================================================================
def cmd_validate_spec(args):
    gfx_engine, cinema_engine = _load_visual_engines()
    from PIL import Image

    spec_path = Path(args.spec)
    spec_dir = spec_path.parent.resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    meta = spec.get("meta", {})
    engine = gfx_engine.GraphicsEngine(meta)
    builtins = set(engine.get_builtin_builders().keys())
    customs = set(gfx_engine.load_custom_builders(args.custom_scenes).keys()) if args.custom_scenes else set()
    cinema_types = set(cinema_engine.CINEMA_VISUAL_TYPES)
    known = builtins | customs | cinema_types

    errors: list[str] = []
    warnings: list[str] = []

    try:
        lexicon = load_lexicon(meta, args.lexicon)
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as e:
        lexicon = {}
        errors.append(f"Lexicon error: {e}")

    scenes = spec.get("scenes", [])
    if not scenes:
        errors.append("Specification contains zero scenes.")

    raw_str = json.dumps(spec, ensure_ascii=False)
    for bad_ch, repl in gfx_engine.UNSAFE_GLYPH_SUBS.items():
        if bad_ch in raw_str:
            warnings.append(f"Auto-sanitizable glyph U+{ord(bad_ch):04X} ('{bad_ch}') detected; engine will map it to '{repl}'.")

    seen_ids = set()
    alias_warned = False
    for idx, sc in enumerate(scenes):
        sid = sc.get("id", f"index_{idx}")
        try:
            sid = validate_scene_id(sid)
        except ValueError as e:
            errors.append(str(e))
        if sid in seen_ids:
            errors.append(f"Duplicate scene id '{sid}'.")
        seen_ids.add(sid)

        vtype = sc.get("visual_type")
        if vtype not in known:
            errors.append(f"Scene {sid}: unknown visual_type '{vtype}'. Available: {sorted(known)}")
        elif vtype in cinema_types:
            try:
                asset_path = cinema_engine.get_scene_asset_path(sc, spec_dir)
                if vtype == "static_visual" and asset_path is not None:
                    layout = sc.get("layout") or {}
                    if bool(layout.get("strict_1080p", True)):
                        with Image.open(asset_path) as im:
                            if im.size != (gfx_engine.W, gfx_engine.H):
                                errors.append(
                                    f"Scene {sid}: static_visual {asset_path.name} is {im.size[0]}x{im.size[1]}, "
                                    f"expected {gfx_engine.W}x{gfx_engine.H} (or set strict_1080p=false)."
                                )
            except (ValueError, FileNotFoundError, OSError) as e:
                errors.append(f"Scene {sid}: {e}")

        beats = sc.get("beats", [])
        if not beats:
            errors.append(f"Scene {sid}: beats[] must contain at least one beat.")
        for b_i, b in enumerate(beats):
            if ("tts_text" in b or "display_text" in b) and not alias_warned:
                warnings.append("Using alias beat keys ('tts_text'/'display_text'); canonical schema keys are 'tts'/'sub'.")
                alias_warned = True
            if not get_beat_tts_text(b) or not get_beat_sub_text(b):
                errors.append(f"Scene {sid} beat {b_i}: both spoken ('tts'/'tts_text') and display ('sub'/'display_text') text must be non-empty.")

    report = {
        "valid": len(errors) == 0,
        "scene_count": len(scenes),
        "cinema_scene_count": sum(1 for s in scenes if s.get("visual_type") in cinema_types),
        "total_beats": sum(len(s.get("beats", [])) for s in scenes),
        "lexicon_entries": len(lexicon),
        "has_cv2": cinema_engine.HAS_CV2,
        "resolved_fonts": engine._font_paths,
        "errors": errors,
        "warnings": warnings,
    }
    write_json_output(report, args.output)
    if errors:
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        sys.exit(1)


# ==============================================================================
# Subcommand 2: synthesize (Audio-First + Mastering + Beat Align + SRT/MD)
# ==============================================================================
def cmd_synthesize(args):
    import numpy as np

    require_ffmpeg()
    spec_path = Path(args.spec)
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    meta = spec.get("meta", {})
    scenes = spec.get("scenes", [])
    for sc in scenes:
        validate_scene_id(sc.get("id"))

    lexicon = load_lexicon(meta, args.lexicon)
    work_dir = Path(args.work_dir)
    audio_dir = work_dir / "audio"
    prep_dir = audio_dir / "prepared"
    master_dir = audio_dir / "mastered"
    audio_dir.mkdir(parents=True, exist_ok=True)
    prep_dir.mkdir(parents=True, exist_ok=True)
    master_dir.mkdir(parents=True, exist_ok=True)

    voice = args.voice or meta.get("voice", "")
    style_prompt = meta.get("style_prompt", "")
    default_speaker = str(meta.get("default_speaker") or "narrator")

    uncached = [
        s["id"] for s in scenes
        if not (audio_dir / f"{s['id']}.wav").exists() or (audio_dir / f"{s['id']}.wav").stat().st_size < 2000
    ]
    prov_name, prov_obj = ("cached", None)
    if uncached:
        prov_name, prov_obj = resolve_tts_provider(args.provider, voice, style_prompt, args.wav_dir)

    lead_in, tail_pad = 0.55, 0.85
    tempo = float(args.tempo)
    used_models: list[str] = []
    warnings: list[str] = []

    # Pass A: synthesize (or ingest) raw WAVs and prepare trimmed/tempo-adjusted intermediates
    prepared_items: list[dict] = []
    for idx, sc in enumerate(scenes):
        sid = sc["id"]
        speaker = str(sc.get("speaker") or default_speaker)
        raw_wav = audio_dir / f"{sid}.wav"
        if not raw_wav.exists() or raw_wav.stat().st_size < 2000:
            if prov_name == "wav-dir":
                src = prov_obj / f"{sid}.wav"
                if not src.exists():
                    raise RuntimeError(f"Missing pre-recorded WAV: {src}")
                normalize_any_audio_to_wav(src, raw_wav)
                used_models.append("wav-dir")
            else:
                spoken_beats = [apply_lexicon(get_beat_tts_text(b), lexicon) for b in sc["beats"]]
                full_tts = " ".join(t for t in spoken_beats if t)
                print(f"[{idx+1:02d}/{len(scenes)}] Synthesizing {sid} via {prov_name}...", file=sys.stderr)
                used = prov_obj.synthesize_to_wav(full_tts, raw_wav)
                used_models.append(used)

        prep_wav = prep_dir / f"{sid}.wav"
        _, _, centroid_hz, voiced_dur_s = prepare_scene_audio_wav(raw_wav, prep_wav, tempo=tempo)
        prepared_items.append({
            "id": sid,
            "speaker": speaker,
            "prep_wav": prep_wav,
            "centroid_hz": centroid_hz,
            "voiced_dur_s": voiced_dur_s,
        })

    unique_models = sorted(set(used_models))
    if len(unique_models) > 1:
        warnings.append(
            f"Multiple TTS checkpoints/models used across scenes ({unique_models}); verify timbre consistency."
        )

    # Pass B: opt-in guarded spectral-tilt EQ (grouped strictly by speaker, pre-loudnorm)
    timbre_plan = {}
    if args.match_timbre:
        timbre_plan = compute_timbre_eq_gains(prepared_items)

    # Pass C: master each scene to 48 kHz stereo -16.0 LUFS BEFORE timing/SRT generation
    timeline, master_pcm, srt_entries = [], [], []
    global_t, srt_idx = 0.0, 1
    lead_zeros = np.zeros((int(round(lead_in * MASTER_SAMPLE_RATE)), 2), dtype=np.int16)
    tail_zeros = np.zeros((int(round(tail_pad * MASTER_SAMPLE_RATE)), 2), dtype=np.int16)

    for sc, p_item in zip(scenes, prepared_items):
        sid = sc["id"]
        eq_info = timbre_plan.get(sid, {"gain_db": 0.0, "reason": "disabled"})
        mastered_wav = master_dir / f"{sid}.wav"
        m_stats = master_scene_wav(
            p_item["prep_wav"],
            mastered_wav,
            timbre_eq_db=float(eq_info.get("gain_db", 0.0)),
            target_lufs=TARGET_LUFS,
            sr=MASTER_SAMPLE_RATE,
            channels=2,
        )

        # Align beat pauses strictly on the mastered waveform clock
        arr_mono, arr_sr = load_pcm_mono(mastered_wav)
        speech_dur = len(arr_mono) / max(1, arr_sr)
        spans = find_pause_boundaries(arr_mono, sc["beats"], sr=arr_sr)

        pcm_i16, pcm_sr, pcm_ch = load_pcm_int16(mastered_wav)
        if pcm_sr != MASTER_SAMPLE_RATE or pcm_ch != 2:
            raise RuntimeError(f"Expected {MASTER_SAMPLE_RATE}Hz stereo mastered WAV for {sid}, got {pcm_sr}Hz {pcm_ch}ch.")
        scene_audio = np.vstack([lead_zeros, pcm_i16, tail_zeros])
        scene_dur = scene_audio.shape[0] / MASTER_SAMPLE_RATE
        master_pcm.append(scene_audio)

        beats_info = []
        for b_i, (b, (bs, be)) in enumerate(zip(sc["beats"], spans)):
            ls, le = round(lead_in + bs, 3), round(lead_in + be, 3)
            as_t, ae_t = round(global_t + ls, 3), round(global_t + le, 3)
            sub_txt = get_beat_sub_text(b)
            disp_txt = get_beat_display_text(b)
            beats_info.append({
                "index": b_i,
                "local_start": ls,
                "local_end": le,
                "abs_start": as_t,
                "abs_end": ae_t,
                "sub": sub_txt,
                "display_text": disp_txt,
            })
            for c_start, c_end, c_txt in split_sub_cues(sub_txt, as_t, ae_t, gap_s=0.05):
                if srt_entries:
                    prev_end = srt_entries[-1][2]
                    if c_start < prev_end:
                        c_start = prev_end
                    if c_end <= c_start:
                        c_end = round(c_start + 0.05, 3)
                srt_entries.append((srt_idx, c_start, c_end, c_txt))
                srt_idx += 1

        timeline.append({
            "id": sid,
            "act": sc.get("act", 1),
            "speaker": p_item["speaker"],
            "section_tag": sc.get("section_tag", ""),
            "title": sc["title"],
            "visual_type": sc["visual_type"],
            "layout": sc.get("layout", {}),
            "start_s": round(global_t, 3),
            "duration_s": round(scene_dur, 3),
            "end_s": round(global_t + scene_dur, 3),
            "speech_dur_s": round(speech_dur, 3),
            "voiced_dur_s": p_item["voiced_dur_s"],
            "measured_lufs": m_stats["measured_lufs"],
            "measured_tp_db": m_stats["measured_tp_db"],
            "short_clip": m_stats["short_clip"],
            "mastering_mode": m_stats["mastering_mode"],
            "timbre_eq_db": m_stats["timbre_eq_db"],
            "timbre_eq_reason": eq_info.get("reason", "disabled"),
            "beats": beats_info,
        })
        global_t += scene_dur

    master_wav = work_dir / "master_narration.wav"
    save_wav(master_wav, np.vstack(master_pcm).tobytes(), sr=MASTER_SAMPLE_RATE, channels=2)

    srt_path = Path(args.srt_out)
    write_srt(srt_entries, srt_path)

    script_md = Path(args.script_out)
    write_script_md(meta, scenes, timeline, global_t, script_md)

    out_data = {
        "provider": prov_name,
        "models_used": unique_models,
        "mastered": True,
        "target_lufs": TARGET_LUFS,
        "match_timbre": bool(args.match_timbre),
        "tempo": tempo,
        "total_duration_s": round(global_t, 3),
        "sample_rate": MASTER_SAMPLE_RATE,
        "channels": 2,
        "master_wav": str(master_wav.resolve()),
        "srt_path": str(srt_path.resolve()),
        "script_md_path": str(script_md.resolve()),
        "cue_count": len(srt_entries),
        "warnings": warnings,
        "scenes": timeline,
    }
    write_json_output(out_data, args.output)


# ==============================================================================
# Subcommand 3: master-audio (Spec-less Tier 1 Deck Mode WAV Mastering)
# ==============================================================================
def cmd_master_audio(args):
    import numpy as np

    require_ffmpeg()
    wav_dir = Path(args.wav_dir)
    if not wav_dir.is_dir():
        raise FileNotFoundError(f"--wav-dir does not exist or is not a directory: {wav_dir}")
    wav_files = sorted(p for p in wav_dir.iterdir() if p.is_file() and p.suffix.lower() == ".wav")
    if not wav_files:
        raise RuntimeError(f"No .wav files found in {wav_dir}")

    speakers_map: dict[str, str] = {}
    if args.speakers_json:
        sp_path = Path(args.speakers_json)
        if not sp_path.is_file():
            raise FileNotFoundError(f"--speakers-json not found: {sp_path}")
        speakers_map = json.loads(sp_path.read_text(encoding="utf-8-sig"))

    lead_in = max(0.0, float(args.lead_in))
    tail_pad = max(0.0, float(args.tail_pad))
    lead_zeros = np.zeros((int(round(lead_in * MASTER_SAMPLE_RATE)), 2), dtype=np.int16)
    tail_zeros = np.zeros((int(round(tail_pad * MASTER_SAMPLE_RATE)), 2), dtype=np.int16)

    with tempfile.TemporaryDirectory(prefix="vl_master_") as td:
        tmp = Path(td)
        prepared_items = []
        for wp in wav_files:
            sid = wp.stem
            norm_wav = tmp / f"{sid}_norm.wav"
            prep_wav = tmp / f"{sid}_prep.wav"
            normalize_any_audio_to_wav(wp, norm_wav)
            _, _, centroid_hz, voiced_dur_s = prepare_scene_audio_wav(norm_wav, prep_wav, tempo=1.0)
            speaker = str(speakers_map.get(sid) or speakers_map.get(wp.name) or "narrator")
            prepared_items.append({
                "id": sid,
                "speaker": speaker,
                "source_wav": str(wp.resolve()),
                "prep_wav": prep_wav,
                "centroid_hz": centroid_hz,
                "voiced_dur_s": voiced_dur_s,
            })

        timbre_plan = compute_timbre_eq_gains(prepared_items) if args.match_timbre else {}
        stitched = []
        scenes_report = []
        global_t = 0.0
        for p_item in prepared_items:
            sid = p_item["id"]
            eq_info = timbre_plan.get(sid, {"gain_db": 0.0, "reason": "disabled"})
            m_wav = tmp / f"{sid}_master.wav"
            m_stats = master_scene_wav(
                p_item["prep_wav"],
                m_wav,
                timbre_eq_db=float(eq_info.get("gain_db", 0.0)),
                target_lufs=TARGET_LUFS,
                sr=MASTER_SAMPLE_RATE,
                channels=2,
            )
            pcm_i16, _, _ = load_pcm_int16(m_wav)
            parts = [x for x in (lead_zeros, pcm_i16, tail_zeros) if x.shape[0] > 0]
            block = np.vstack(parts)
            dur_s = block.shape[0] / MASTER_SAMPLE_RATE
            stitched.append(block)
            scenes_report.append({
                "id": sid,
                "speaker": p_item["speaker"],
                "source_wav": p_item["source_wav"],
                "start_s": round(global_t, 3),
                "duration_s": round(dur_s, 3),
                "end_s": round(global_t + dur_s, 3),
                "voiced_dur_s": p_item["voiced_dur_s"],
                "measured_lufs": m_stats["measured_lufs"],
                "measured_tp_db": m_stats["measured_tp_db"],
                "short_clip": m_stats["short_clip"],
                "mastering_mode": m_stats["mastering_mode"],
                "timbre_eq_db": m_stats["timbre_eq_db"],
                "timbre_eq_reason": eq_info.get("reason", "disabled"),
            })
            global_t += dur_s

        wav_out = Path(args.wav_out)
        save_wav(wav_out, np.vstack(stitched).tobytes(), sr=MASTER_SAMPLE_RATE, channels=2)

    report = {
        "mastered": True,
        "target_lufs": TARGET_LUFS,
        "match_timbre": bool(args.match_timbre),
        "sample_rate": MASTER_SAMPLE_RATE,
        "channels": 2,
        "master_wav": str(wav_out.resolve()),
        "total_duration_s": round(global_t, 3),
        "scene_count": len(scenes_report),
        "scenes": scenes_report,
    }
    write_json_output(report, args.output)


# ==============================================================================
# Subcommand 4: preview (Slide + Cinema 1080p QA PNGs)
# ==============================================================================
def cmd_preview(args):
    gfx_engine, cinema_engine = _load_visual_engines()
    from PIL import Image

    spec_path = Path(args.spec)
    spec_dir = spec_path.parent.resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    timings = json.loads(Path(args.timings).read_text(encoding="utf-8-sig"))
    engine = gfx_engine.GraphicsEngine(spec.get("meta", {}))
    custom_builders = gfx_engine.load_custom_builders(args.custom_scenes)
    spec_by_id = {s["id"]: s for s in spec.get("scenes", [])}

    preview_dir = Path(args.preview_dir)
    preview_dir.mkdir(parents=True, exist_ok=True)
    filter_ids = {s.strip() for s in args.scenes.split(",") if s.strip()} if args.scenes else None

    scenes = timings["scenes"]
    rendered = []
    for idx, sm in enumerate(scenes):
        if filter_ids and sm["id"] not in filter_ids:
            continue
        merged = _merge_scene_with_spec(sm, spec_by_id)
        sid = validate_scene_id(merged.get("id"))
        out_png = preview_dir / f"{sid}_preview.png"
        if merged["visual_type"] in cinema_engine.CINEMA_VISUAL_TYPES:
            cinema_engine.render_cinema_preview(merged, engine, out_png, spec_dir=spec_dir)
        else:
            base, layers = _dispatch_slide_scene(merged, idx, len(scenes), engine, custom_builders)
            frame = _render_slide_frame(base, layers, merged["duration_s"] * 0.94)
            Image.fromarray(frame).save(str(out_png))
            del base, layers
            gc.collect()
        rendered.append({"scene_id": sid, "visual_type": merged["visual_type"], "preview_png": str(out_png.resolve())})

    write_json_output({"rendered_count": len(rendered), "previews": rendered}, args.output)


# ==============================================================================
# Subcommand 5: render (Unified Hash-Cached Per-Scene Encoder + Lossless Mux)
# ==============================================================================
def _encode_slide_segment(
    merged: dict,
    idx: int,
    total: int,
    meta: dict,
    custom_builders: dict,
    seg_path: Path,
    log_path: Path,
    n_frames: int,
    fps: int,
    crf: int,
    threads: int,
    prev_tail,
    xfade_frames: int,
    gfx_engine,
    cinema_engine,
):
    import numpy as np

    sid = merged["id"]
    # Instantiate a fresh GraphicsEngine per call so fonts are thread-safe under workers > 1
    engine = gfx_engine.GraphicsEngine(meta)
    base, layers = _dispatch_slide_scene(merged, idx, total, engine, custom_builders)
    seg_cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{gfx_engine.W}x{gfx_engine.H}", "-r", str(fps), "-i", "-",
        "-vf", "setsar=1",
        *cinema_engine.uniform_h264_flags(fps, crf, threads, tune_still=True),
        str(seg_path),
    ]
    log_path.parent.mkdir(parents=True, exist_ok=True)
    last_frame = None
    with open(log_path, "wb") as flog:
        proc = subprocess.Popen(seg_cmd, stdin=subprocess.PIPE, stderr=flog)
        broken_pipe = False
        c_key, c_frame, c_bytes = None, None, None
        try:
            for fi in range(n_frames):
                lt = fi / fps
                in_xfade = prev_tail is not None and xfade_frames > 0 and fi < xfade_frames
                skey = None if in_xfade else _scene_state_key(layers, lt)
                if skey is not None and skey == c_key and c_bytes is not None:
                    f_bytes, frame = c_bytes, c_frame
                else:
                    frame = _render_slide_frame(base, layers, lt)
                    if in_xfade:
                        alpha = int(round(gfx_engine.ease_in_out(fi / xfade_frames) * 256))
                        frame = ((frame.astype(np.uint16) * alpha + prev_tail.astype(np.uint16) * (256 - alpha)) >> 8).astype(np.uint8)
                    f_bytes = frame.tobytes()
                    if skey is not None:
                        c_key, c_frame, c_bytes = skey, frame, f_bytes
                proc.stdin.write(f_bytes)
                if fi == n_frames - 1:
                    last_frame = frame.copy()
        except BrokenPipeError:
            broken_pipe = True
        finally:
            try:
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.close()
            except OSError:
                pass
            try:
                rc = proc.wait(timeout=180)
            except subprocess.TimeoutExpired:
                proc.kill()
                rc = proc.wait()
    del base, layers, c_frame, c_bytes
    gc.collect()
    if rc != 0 or broken_pipe:
        tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:] if log_path.exists() else ""
        raise RuntimeError(f"FFmpeg segment encode failed on {sid} (exit {rc}). Log {log_path}:\n{tail}")
    return last_frame


def cmd_render(args):
    gfx_engine, cinema_engine = _load_visual_engines()
    require_ffmpeg()
    t0 = time.monotonic()

    spec_path = Path(args.spec)
    spec_dir = spec_path.parent.resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    timings = json.loads(Path(args.timings).read_text(encoding="utf-8-sig"))
    meta = spec.get("meta", {})
    custom_builders = gfx_engine.load_custom_builders(args.custom_scenes)
    spec_by_id = {s["id"]: s for s in spec.get("scenes", [])}

    fps = int(args.fps)
    crf = int(args.crf)
    threads = max(1, int(args.threads))
    workers = max(1, min(3, int(args.workers)))
    scenes = timings["scenes"]
    merged_scenes = [_merge_scene_with_spec(sm, spec_by_id) for sm in scenes]
    has_cinema = any(ms["visual_type"] in cinema_engine.CINEMA_VISUAL_TYPES for ms in merged_scenes)

    if args.transition == "auto":
        transition = "cut" if (has_cinema or workers > 1) else "xfade"
    else:
        transition = args.transition
    if transition == "xfade" and workers > 1:
        print("Note: transition='xfade' requires sequential rendering; forcing --workers 1.", file=sys.stderr)
        workers = 1
    if transition == "xfade" and has_cinema:
        print("Note: cinema scenes use independent cuts; switching transition to 'cut'.", file=sys.stderr)
        transition = "cut"
    xfade_frames = int(round(0.35 * fps)) if transition == "xfade" else 0

    work_dir = Path(args.work_dir)
    seg_dir = work_dir / "segments"
    log_dir = work_dir / "logs"
    seg_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)

    # Cumulative frame boundaries keep video locked within ±0.5 frame of master audio clock
    frame_counts: list[int] = []
    prev_end_frame = 0
    for idx, ms in enumerate(merged_scenes):
        if "end_s" in ms:
            end_frame = int(round(float(ms["end_s"]) * fps))
        else:
            end_frame = prev_end_frame + int(round(float(ms["duration_s"]) * fps))
        n_fr = max(1, end_frame - prev_end_frame)
        frame_counts.append(n_fr)
        prev_end_frame += n_fr

    # Compute content-hash cache keys
    cache_keys: list[str] = []
    prev_key = None
    for ms, n_fr in zip(merged_scenes, frame_counts):
        sid = validate_scene_id(ms.get("id"))
        ms["id"] = sid
        ckey = cinema_engine.compute_scene_cache_key(
            ms, meta, n_fr, fps, crf, transition,
            spec_dir=spec_dir,
            custom_scenes_path=args.custom_scenes,
            prev_scene_hash=prev_key,
        )
        cache_keys.append(ckey)
        prev_key = ckey

    seg_files = [seg_dir / f"{ms['id']}.mp4" for ms in merged_scenes]
    cache_hits = 0
    cache_misses = 0

    def _is_cached(idx: int) -> bool:
        if args.no_cache:
            return False
        sp = seg_files[idx]
        hp = seg_dir / f"{merged_scenes[idx]['id']}.sha256"
        return sp.exists() and sp.stat().st_size > 0 and hp.exists() and hp.read_text(encoding="utf-8").strip() == cache_keys[idx]

    def _mark_cached(idx: int) -> None:
        hp = seg_dir / f"{merged_scenes[idx]['id']}.sha256"
        hp.write_text(cache_keys[idx], encoding="utf-8")

    if transition == "xfade" or workers == 1:
        prev_tail = None
        for idx, ms in enumerate(merged_scenes):
            sid = ms["id"]
            n_fr = frame_counts[idx]
            sp = seg_files[idx]
            if _is_cached(idx):
                cache_hits += 1
                print(f"[{idx+1:02d}/{len(merged_scenes)}] Cache HIT {sid} ({n_fr} frames)", file=sys.stderr)
                prev_tail = None  # Lazily extracted only if the next scene misses cache
                continue
            cache_misses += 1
            if transition == "xfade" and idx > 0 and prev_tail is None:
                prev_tail = _extract_last_frame_rgb(seg_files[idx - 1])
            print(f"[{idx+1:02d}/{len(merged_scenes)}] Encoding {sid} ({ms['visual_type']}, {n_fr} frames)...", file=sys.stderr)
            log_path = log_dir / f"ffmpeg_{sid}.log"
            if ms["visual_type"] in cinema_engine.CINEMA_VISUAL_TYPES:
                eng = gfx_engine.GraphicsEngine(meta)
                cinema_engine.encode_cinema_scene(ms, eng, sp, log_path, n_fr, fps, crf, threads, spec_dir=spec_dir)
                prev_tail = None
            else:
                prev_tail = _encode_slide_segment(
                    ms, idx, len(merged_scenes), meta, custom_builders,
                    sp, log_path, n_fr, fps, crf, threads,
                    prev_tail, xfade_frames, gfx_engine, cinema_engine,
                )
            _mark_cached(idx)
    else:
        to_encode = []
        for idx, ms in enumerate(merged_scenes):
            if _is_cached(idx):
                cache_hits += 1
                print(f"[{idx+1:02d}/{len(merged_scenes)}] Cache HIT {ms['id']} ({frame_counts[idx]} frames)", file=sys.stderr)
            else:
                cache_misses += 1
                to_encode.append(idx)

        def _worker(idx: int):
            ms = merged_scenes[idx]
            sid = ms["id"]
            n_fr = frame_counts[idx]
            sp = seg_files[idx]
            log_path = log_dir / f"ffmpeg_{sid}.log"
            print(f"[{idx+1:02d}/{len(merged_scenes)}] Encoding {sid} ({ms['visual_type']}, {n_fr} frames)...", file=sys.stderr)
            if ms["visual_type"] in cinema_engine.CINEMA_VISUAL_TYPES:
                eng = gfx_engine.GraphicsEngine(meta)
                cinema_engine.encode_cinema_scene(ms, eng, sp, log_path, n_fr, fps, crf, threads, spec_dir=spec_dir)
            else:
                _encode_slide_segment(
                    ms, idx, len(merged_scenes), meta, custom_builders,
                    sp, log_path, n_fr, fps, crf, threads,
                    None, 0, gfx_engine, cinema_engine,
                )
            _mark_cached(idx)

        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_worker, i) for i in to_encode]
            for fut in as_completed(futs):
                fut.result()

    concat_txt = seg_dir / "concat.txt"
    concat_txt.write_text("".join(f"file '{escape_concat_path(p)}'\n" for p in seg_files), encoding="utf-8", newline="\n")

    mp4_out = Path(args.mp4_out)
    mp4_out.parent.mkdir(parents=True, exist_ok=True)
    sub_lang = meta.get("subtitles_lang_code", "eng")
    already_mastered = bool(timings.get("mastered", False))

    mux_cmd = [
        "ffmpeg", "-y", "-loglevel", "warning",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", str(timings["master_wav"]),
    ]
    if not args.no_soft_subs:
        mux_cmd.extend(["-i", str(Path(args.srt).resolve())])
    mux_cmd.extend(["-map", "0:v:0", "-map", "1:a:0"])
    if not args.no_soft_subs:
        mux_cmd.extend(["-map", "2:s:0"])
    mux_cmd.extend([
        "-c:v", "copy",
        "-c:a", "aac", "-ar", str(MASTER_SAMPLE_RATE), "-ac", "2", "-b:a", "192k",
    ])
    # Skip mux-time loudnorm when audio was already mastered in synthesize (prevents double-normalization)
    if not already_mastered:
        mux_cmd.extend(["-af", f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11"])
    if not args.no_soft_subs:
        mux_cmd.extend(["-c:s", "mov_text", "-metadata:s:s:0", f"language={sub_lang}"])
    mux_cmd.extend([
        "-metadata", f"title={meta.get('title') or merged_scenes[0]['title']}",
        "-movflags", "+faststart",
        str(mp4_out),
    ])

    res = run_cmd(mux_cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg final mux failed: {res.stderr[-1500:]}")

    total_frames = sum(frame_counts)
    write_json_output({
        "mp4_out": str(mp4_out.resolve()),
        "size_bytes": mp4_out.stat().st_size,
        "frames_written": total_frames,
        "duration_s": round(total_frames / fps, 3),
        "transition": transition,
        "workers": workers,
        "cache_hits": cache_hits,
        "cache_misses": cache_misses,
        "double_loudnorm_skipped": already_mastered,
        "soft_subtitles": not args.no_soft_subs,
        "elapsed_s": round(time.monotonic() - t0, 2),
    }, args.output)


# ==============================================================================
# Subcommand 6: verify (Unified Pre-Delivery QA Gate for Tiers 1, 2A & 2B)
# ==============================================================================
def cmd_verify(args):
    srt_path = Path(args.srt)
    srt_report = lint_srt(srt_path)
    failures = list(srt_report["errors"])
    warnings = list(srt_report["warnings"])

    spec = None
    if args.spec:
        spec_p = Path(args.spec)
        if not spec_p.is_file():
            raise FileNotFoundError(f"Spec file not found: {spec_p}")
        spec = json.loads(spec_p.read_text(encoding="utf-8-sig"))

    # Zero-leak audit across .srt, optional .md script, and optional spec overlay text
    zero_leak_report = None
    if args.lexicon or args.spec or args.script:
        lexicon = load_lexicon(spec.get("meta") if spec else None, args.lexicon)
        sources = {"srt": srt_path.read_text(encoding="utf-8-sig") if srt_path.exists() else ""}
        if args.script:
            sp = Path(args.script)
            if not sp.is_file():
                raise FileNotFoundError(f"Script file not found: {sp}")
            sources["script_md"] = sp.read_text(encoding="utf-8-sig")
        if spec is not None:
            sources["overlays"] = _collect_overlay_texts(spec)
        zero_leak_report = check_zero_leak(sources, lexicon)
        failures.extend(zero_leak_report["errors"])

    # Loudness spread audit from audio_timings.json (or master-audio report)
    loudness_report = None
    if args.timings:
        tp = Path(args.timings)
        if not tp.is_file():
            raise FileNotFoundError(f"Timings file not found: {tp}")
        timings = json.loads(tp.read_text(encoding="utf-8-sig"))
        loudness_report = check_loudness_spread(timings, target_lufs=TARGET_LUFS, max_spread_lu=1.0)
        failures.extend(loudness_report["errors"])
        warnings.extend(loudness_report["warnings"])

    # Optional MP4 stream / sync / decoded frame verification (required for Tiers 2A/2B)
    mp4_report = None
    if args.mp4:
        require_ffmpeg()
        mp4 = Path(args.mp4)
        if not mp4.exists() or mp4.stat().st_size == 0:
            raise RuntimeError(f"MP4 file missing or empty: {mp4}")

        probe = run_cmd(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(mp4)],
            capture_output=True, text=True, check=True,
        )
        info = json.loads(probe.stdout)
        streams = {s.get("codec_type"): s for s in info.get("streams", [])}
        if "video" not in streams:
            failures.append("Missing video stream")
        if "audio" not in streams:
            failures.append("Missing audio stream")
        if not args.allow_no_soft_subs and "subtitle" not in streams:
            failures.append("Missing embedded mov_text subtitle stream (pass --allow-no-soft-subs for external .srt only)")

        v_dur = float(streams.get("video", {}).get("duration") or info["format"].get("duration", 0.0))
        a_dur = float(streams.get("audio", {}).get("duration") or v_dur)
        av_delta = abs(v_dur - a_dur)
        if av_delta > 0.35:
            failures.append(f"Audio/video duration drift too high: {av_delta:.3f}s")

        extracted = []
        if args.sample_dir and args.sample_count > 0:
            sample_dir = Path(args.sample_dir)
            sample_dir.mkdir(parents=True, exist_ok=True)
            n_samples = max(1, int(args.sample_count))
            for i in range(n_samples):
                ts = max(0.2, v_dur * ((i + 0.5) / n_samples))
                out_png = sample_dir / f"verify_{i+1:02d}_{int(ts)}s.png"
                run_cmd(
                    ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4), "-frames:v", "1", str(out_png)],
                    check=True,
                )
                if not out_png.exists() or out_png.stat().st_size == 0:
                    failures.append(f"Failed to decode verification frame at {ts:.2f}s")
                else:
                    extracted.append(str(out_png.resolve()))

        mp4_report = {
            "mp4_path": str(mp4.resolve()),
            "size_bytes": mp4.stat().st_size,
            "video_codec": streams.get("video", {}).get("codec_name"),
            "width": streams.get("video", {}).get("width"),
            "height": streams.get("video", {}).get("height"),
            "audio_codec": streams.get("audio", {}).get("codec_name"),
            "audio_sample_rate": streams.get("audio", {}).get("sample_rate"),
            "has_soft_subtitle": "subtitle" in streams,
            "video_duration_s": round(v_dur, 3),
            "audio_duration_s": round(a_dur, 3),
            "av_delta_s": round(av_delta, 4),
            "sample_frames": extracted,
        }

    report = {
        "passed": len(failures) == 0,
        "srt": srt_report,
        "zero_leak": zero_leak_report,
        "loudness": loudness_report,
        "mp4": mp4_report,
        "warnings": warnings,
        "failures": failures,
    }
    write_json_output(report, args.output)
    if failures:
        print(f"Verification failed: {failures}", file=sys.stderr)
        sys.exit(1)


# ==============================================================================
# CLI Entrypoint
# ==============================================================================
def main():
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Video Lecture Studio Unified CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate-spec", help="Validate lecture JSON spec (slide + cinema), lexicon, assets, and fonts")
    p_val.add_argument("--spec", required=True)
    p_val.add_argument("--custom-scenes", default=None)
    p_val.add_argument("--lexicon", default=None)
    p_val.add_argument("--output", required=True)

    p_syn = sub.add_parser("synthesize", help="Apply lexicon, synthesize/ingest WAVs, master to -16 LUFS, align beats, write .srt/.md")
    p_syn.add_argument("--spec", required=True)
    p_syn.add_argument("--work-dir", required=True)
    p_syn.add_argument("--srt-out", required=True)
    p_syn.add_argument("--script-out", required=True)
    p_syn.add_argument("--provider", choices=["auto", "gemini", "openai", "edge-tts", "wav-dir"], default="auto")
    p_syn.add_argument("--wav-dir", default=None)
    p_syn.add_argument("--voice", default="")
    p_syn.add_argument("--tempo", type=float, default=1.15)
    p_syn.add_argument("--lexicon", default=None)
    p_syn.add_argument("--match-timbre", action="store_true", help="Opt-in guarded same-speaker spectral-tilt EQ")
    p_syn.add_argument("--output", required=True)

    p_mas = sub.add_parser("master-audio", help="Master and stitch a folder of WAVs (spec-less Tier 1 Deck Mode)")
    p_mas.add_argument("--wav-dir", required=True)
    p_mas.add_argument("--wav-out", required=True)
    p_mas.add_argument("--speakers-json", default=None)
    p_mas.add_argument("--match-timbre", action="store_true", help="Opt-in guarded same-speaker spectral-tilt EQ")
    p_mas.add_argument("--lead-in", type=float, default=0.55)
    p_mas.add_argument("--tail-pad", type=float, default=0.85)
    p_mas.add_argument("--output", required=True)

    p_pre = sub.add_parser("preview", help="Render 1080p QA preview PNGs for slide and cinema scenes")
    p_pre.add_argument("--spec", required=True)
    p_pre.add_argument("--timings", required=True)
    p_pre.add_argument("--preview-dir", required=True)
    p_pre.add_argument("--scenes", default="")
    p_pre.add_argument("--custom-scenes", default=None)
    p_pre.add_argument("--output", required=True)

    p_ren = sub.add_parser("render", help="Render hash-cached 1080p H.264 MP4 with 48 kHz AAC and optional soft subtitles")
    p_ren.add_argument("--spec", required=True)
    p_ren.add_argument("--timings", required=True)
    p_ren.add_argument("--work-dir", required=True)
    p_ren.add_argument("--srt", required=True)
    p_ren.add_argument("--mp4-out", required=True)
    p_ren.add_argument("--custom-scenes", default=None)
    p_ren.add_argument("--fps", type=int, default=30)
    p_ren.add_argument("--crf", type=int, default=18)
    p_ren.add_argument("--threads", type=int, default=2)
    p_ren.add_argument("--workers", type=int, default=1, help="Parallel scene workers (1-3; default 1 for 8 GB hosts)")
    p_ren.add_argument("--transition", choices=["auto", "xfade", "cut"], default="auto")
    p_ren.add_argument("--no-cache", action="store_true")
    p_ren.add_argument("--no-soft-subs", action="store_true")
    p_ren.add_argument("--output", required=True)

    p_ver = sub.add_parser("verify", help="Unified Pre-Delivery QA Gate (SRT lint, zero-leak, loudness spread, optional MP4)")
    p_ver.add_argument("--srt", required=True)
    p_ver.add_argument("--mp4", default=None)
    p_ver.add_argument("--script", default=None)
    p_ver.add_argument("--spec", default=None)
    p_ver.add_argument("--timings", default=None)
    p_ver.add_argument("--lexicon", default=None)
    p_ver.add_argument("--sample-dir", default=None)
    p_ver.add_argument("--sample-count", type=int, default=4)
    p_ver.add_argument("--allow-no-soft-subs", action="store_true")
    p_ver.add_argument("--output", required=True)

    args = parser.parse_args()
    try:
        if args.command == "validate-spec":
            cmd_validate_spec(args)
        elif args.command == "synthesize":
            cmd_synthesize(args)
        elif args.command == "master-audio":
            cmd_master_audio(args)
        elif args.command == "preview":
            cmd_preview(args)
        elif args.command == "render":
            cmd_render(args)
        elif args.command == "verify":
            cmd_verify(args)
    except (RateLimitError, RuntimeError, FileNotFoundError, ValueError) as e:
        print(f"Error [{type(e).__name__}]: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
