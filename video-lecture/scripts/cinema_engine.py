"""Internal Tier 2B Cinema MP4 visual engine and content-hash segment caching.

Supports three declarative Cinema visual_type layouts:
  - cinema_still   Subpixel Ken Burns (opencv-python-headless WARP_INVERSE_MAP
                   with exact-match Pillow AFFINE BICUBIC fallback) + timed
                   lower-third scrim overlay composited via gfx_engine.Layer
  - static_visual  Pixel-locked 1920x1080 chart/diagram PNG (direct ffmpeg
                   -loop 1 encode when un-overlaid; zero rawvideo IPC waste)
  - motion_clip    Conformed pre-rendered video clip (cover/contain, uniform
                   H.264/BT.709/timescale profile for lossless concat copy)
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from audio_pipeline import run_cmd
from gfx_engine import H, W, GraphicsEngine, Layer, ease_in_out, ease_out_cubic, hex_to_rgb, rgba, sanitize_text

try:
    import cv2  # type: ignore
    HAS_CV2 = True
except ImportError:
    cv2 = None
    HAS_CV2 = False

RENDERER_VERSION = "1.0.0"
CINEMA_VISUAL_TYPES = {"cinema_still", "static_visual", "motion_clip"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv"}


# ==============================================================================
# Asset Validation, Hashing & Uniform H.264 Segment Profile
# ==============================================================================
def uniform_h264_flags(fps: int, crf: int, threads: int, tune_still: bool = False) -> list[str]:
    """Identical H.264/BT.709/timescale flags so -f concat -c:v copy never corrupts."""
    flags = [
        "-an",
        "-r", str(fps),
        "-video_track_timescale", str(fps * 1000),
        "-c:v", "libx264",
        "-profile:v", "high",
        "-level:v", "4.1",
        "-preset", "veryfast",
    ]
    if tune_still:
        flags.extend(["-tune", "stillimage"])
    flags.extend([
        "-crf", str(crf),
        "-threads", str(threads),
        "-rc-lookahead", "12",
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-color_range", "tv",
    ])
    return flags


def resolve_asset_path(raw_path: str, spec_dir: Path | None, allowed_exts: set[str]) -> Path:
    """Resolve and validate an external Cinema image or video asset path."""
    if not raw_path or not isinstance(raw_path, str):
        raise ValueError("Cinema asset path must be a non-empty string.")
    cand = Path(raw_path).expanduser()
    resolved = None
    if cand.is_absolute():
        resolved = cand
    else:
        if spec_dir is not None and (spec_dir / cand).exists():
            resolved = spec_dir / cand
        else:
            resolved = cand
    if not resolved.is_file():
        raise FileNotFoundError(f"Cinema asset file not found: {raw_path}")
    if resolved.suffix.lower() not in allowed_exts:
        raise ValueError(
            f"Unsupported Cinema asset extension '{resolved.suffix}' for {raw_path}. "
            f"Allowed: {sorted(allowed_exts)}"
        )
    return resolved.resolve()


def get_scene_asset_path(scene: dict, spec_dir: Path | None) -> Path | None:
    """Return resolved asset path for a cinema scene, or None for slide scenes."""
    vtype = scene.get("visual_type")
    layout = scene.get("layout") or {}
    if vtype == "cinema_still":
        return resolve_asset_path(layout.get("image") or layout.get("still_path") or "", spec_dir, IMAGE_EXTS)
    if vtype == "static_visual":
        return resolve_asset_path(layout.get("image") or layout.get("chart_path") or "", spec_dir, IMAGE_EXTS)
    if vtype == "motion_clip":
        return resolve_asset_path(layout.get("clip") or layout.get("clip_path") or "", spec_dir, VIDEO_EXTS)
    return None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_scene_cache_key(
    scene: dict,
    meta: dict,
    n_frames: int,
    fps: int,
    crf: int,
    transition: str,
    spec_dir: Path | None = None,
    custom_scenes_path: str | None = None,
    prev_scene_hash: str | None = None,
) -> str:
    """Compute deterministic SHA-256 cache key covering inputs, assets, and encode params."""
    visual_meta = {
        k: meta.get(k)
        for k in ("course", "title", "subtitle", "institution", "module", "year", "theme", "acts_count")
        if k in meta
    }
    asset_hash = None
    if scene.get("visual_type") in CINEMA_VISUAL_TYPES:
        asset_path = get_scene_asset_path(scene, spec_dir)
        if asset_path is not None:
            asset_hash = sha256_file(asset_path)

    custom_hash = sha256_file(Path(custom_scenes_path)) if custom_scenes_path and Path(custom_scenes_path).is_file() else None
    payload = {
        "renderer_version": RENDERER_VERSION,
        "meta": visual_meta,
        "scene": {
            "id": scene.get("id"),
            "act": scene.get("act"),
            "section_tag": scene.get("section_tag"),
            "title": scene.get("title"),
            "visual_type": scene.get("visual_type"),
            "layout": scene.get("layout", {}),
            "beats": [
                {"local_start": b.get("local_start"), "local_end": b.get("local_end")}
                for b in scene.get("beats", [])
            ],
        },
        "n_frames": n_frames,
        "fps": fps,
        "crf": crf,
        "transition": transition,
        "asset_sha256": asset_hash,
        "custom_scenes_sha256": custom_hash,
        "prev_scene_hash": prev_scene_hash if transition == "xfade" else None,
        "has_cv2": HAS_CV2,
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ==============================================================================
# Unified Inverse-Affine Subpixel Ken Burns (OpenCV + Pillow Exact Parity)
# ==============================================================================
def load_still_rgb(path: Path, max_zoom: float = 1.15) -> Image.Image:
    """Load RGB still honoring EXIF orientation and pre-downscaling oversized images."""
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    src_w, src_h = img.size
    max_w = int(round(W * max_zoom * 1.25))
    max_h = int(round(H * max_zoom * 1.25))
    if src_w > W * max_zoom * 1.5 and src_h > H * max_zoom * 1.5:
        scale = max(max_w / src_w, max_h / src_h)
        new_w = max(W, int(round(src_w * scale)))
        new_h = max(H, int(round(src_h * scale)))
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    return img


def compute_inverse_affine(
    src_w: int,
    src_h: int,
    zoom: float,
    pan_x: float = 0.0,
    pan_y: float = 0.0,
) -> tuple[float, float, float, float, float, float]:
    """Return dst->src affine 6-tuple (a, b, c, d, e, f) with cover-fit & pan clamping.

    Shared identically by OpenCV (WARP_INVERSE_MAP) and Pillow (Image.Transform.AFFINE)
    so both backends produce matching direction, scale, and framing without black edges.
    """
    base_scale = max(W / max(1, src_w), H / max(1, src_h))
    scale = max(base_scale, base_scale * max(1.0, float(zoom)))
    crop_w = W / scale
    crop_h = H / scale
    slack_x = max(0.0, (src_w - crop_w) * 0.5)
    slack_y = max(0.0, (src_h - crop_h) * 0.5)
    px = max(-1.0, min(1.0, float(pan_x)))
    py = max(-1.0, min(1.0, float(pan_y)))
    cx = (src_w * 0.5) + px * slack_x
    cy = (src_h * 0.5) + py * slack_y
    inv = 1.0 / scale
    return (inv, 0.0, cx - W * 0.5 * inv, 0.0, inv, cy - H * 0.5 * inv)


def warp_still_frame(
    src_pil: Image.Image,
    src_np: np.ndarray | None,
    affine_inv: tuple[float, float, float, float, float, float],
) -> np.ndarray:
    """Warp a still to 1920x1080 uint8 RGB using subpixel bicubic interpolation."""
    a, b, c, d, e, f = affine_inv
    if HAS_CV2 and src_np is not None:
        mat = np.array([[a, b, c], [d, e, f]], dtype=np.float32)
        return cv2.warpAffine(
            src_np,
            mat,
            (W, H),
            flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
            borderMode=cv2.BORDER_REPLICATE,
        )
    warped = src_pil.transform(
        (W, H),
        Image.Transform.AFFINE,
        (a, b, c, d, e, f),
        resample=Image.Resampling.BICUBIC,
    )
    return np.array(warped, dtype=np.uint8, copy=True)


# ==============================================================================
# Dynamic Alpha-BBox Lower-Third Scrim Overlay (No FFmpeg drawtext Injection)
# ==============================================================================
def build_scrim_layer(engine: GraphicsEngine, scene: dict, duration_s: float) -> Layer | None:
    """Render a compact RGBA lower-third scrim wrapped in gfx_engine.Layer."""
    layout = scene.get("layout") or {}
    scrim = layout.get("scrim")
    if scrim is False or scrim is None:
        # Allow explicit eyebrow/title scrim on cinema_still unless scrim is disabled
        if scene.get("visual_type") == "cinema_still" and (layout.get("eyebrow") or layout.get("caption")):
            scrim = {
                "eyebrow": layout.get("eyebrow", scene.get("section_tag", "")),
                "title": layout.get("caption", scene.get("title", "")),
                "subtitle": layout.get("subtitle", ""),
            }
        else:
            return None
    if isinstance(scrim, dict) and scrim.get("enabled") is False:
        return None

    eyebrow = sanitize_text(str(scrim.get("eyebrow") or ""))
    title = sanitize_text(str(scrim.get("title") or ""))
    subtitle = sanitize_text(str(scrim.get("subtitle") or ""))
    if not (eyebrow or title or subtitle):
        return None

    pad_x, pad_y = 32, 22
    bar_w = 8
    max_text_w = 1320
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    f_eye = engine.get_font("body_bold", 20)
    f_title = engine.get_font("heading", 36)
    f_sub = engine.get_font("body", 24)

    def _wrap_px(text: str, font, max_w: int) -> list[str]:
        if not text:
            return []
        words = text.split()
        if not words:
            return []
        lines, cur = [], words[0]
        for w in words[1:]:
            cand = f"{cur} {w}"
            if draw.textlength(cand, font=font) <= max_w:
                cur = cand
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        return lines[:2]

    eye_lines = [eyebrow.upper()] if eyebrow else []
    title_lines = _wrap_px(title, f_title, max_text_w)
    sub_lines = _wrap_px(subtitle, f_sub, max_text_w)

    block_h = pad_y * 2
    if eye_lines:
        block_h += 30
    block_h += len(title_lines) * 46
    if sub_lines:
        block_h += 6 + len(sub_lines) * 32

    max_line_w = 420
    for ln in eye_lines:
        max_line_w = max(max_line_w, int(draw.textlength(ln, font=f_eye)))
    for ln in title_lines:
        max_line_w = max(max_line_w, int(draw.textlength(ln, font=f_title)))
    for ln in sub_lines:
        max_line_w = max(max_line_w, int(draw.textlength(ln, font=f_sub)))

    box_w = min(W - 140, max_line_w + pad_x * 2 + bar_w + 18)
    x0 = 70
    # Leave bottom margin clear of soft subtitle region when persistent=True
    bottom_margin = 140 if scrim.get("persistent", False) else 76
    y1 = H - bottom_margin
    y0 = max(40, y1 - block_h)

    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y1],
        radius=10,
        fill=(14, 18, 24, 214),
    )
    draw.rounded_rectangle(
        [x0, y0, x0 + bar_w, y1],
        radius=4,
        fill=rgba(engine.PRIMARY, 255),
    )

    tx = x0 + bar_w + 22
    ty = y0 + pad_y
    for ln in eye_lines:
        draw.text((tx, ty), ln, font=f_eye, fill=rgba(engine.PALE, 255))
        ty += 30
    for ln in title_lines:
        draw.text((tx, ty), ln, font=f_title, fill=(255, 255, 255, 255))
        ty += 46
    if sub_lines:
        ty += 4
        for ln in sub_lines:
            draw.text((tx, ty), ln, font=f_sub, fill=(225, 230, 238, 255))
            ty += 32

    start_s = float(scrim.get("start_s", 0.35))
    persistent = bool(scrim.get("persistent", False))
    end_s = None if persistent else float(scrim.get("end_s", max(start_s + 0.8, min(duration_s - 0.5, 5.5))))
    if end_s is not None and end_s >= duration_s:
        end_s = None

    return Layer(canvas, x=0, y=0, start_t=start_s, dur=0.40, anim="fade_slide", slide_dy=14, end_t=end_s, end_dur=0.35)


# ==============================================================================
# Safe Rawvideo Pipe Helper & Scene Encoders
# ==============================================================================
def _pipe_frames_to_ffmpeg(
    cmd: list[str],
    log_path: Path,
    frame_iter,
    sid: str,
) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "wb") as flog:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=flog)
        broken_pipe = False
        try:
            for f_bytes in frame_iter:
                proc.stdin.write(f_bytes)
        except BrokenPipeError:
            broken_pipe = True
        finally:
            try:
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.close()
            except OSError:
                pass
            try:
                rc = proc.wait(timeout=120)
            except subprocess.TimeoutExpired:
                proc.kill()
                rc = proc.wait()
        if rc != 0 or broken_pipe:
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-1200:] if log_path.exists() else ""
            raise RuntimeError(f"FFmpeg encode failed on {sid} (exit {rc}). Log {log_path}:\n{tail}")


def _load_static_visual_rgb(path: Path, layout: dict) -> Image.Image:
    strict = bool(layout.get("strict_1080p", True))
    img = ImageOps.exif_transpose(Image.open(path))
    if strict and img.size != (W, H):
        raise ValueError(
            f"static_visual {path.name} must be exact {W}x{H} pixels, got {img.size[0]}x{img.size[1]}. "
            "Export charts at dpi=100, figsize=(19.2, 10.8) without bbox_inches='tight', or set strict_1080p=false."
        )
    bg_hex = str(layout.get("background", "#FFFFFF"))
    bg_rgb = hex_to_rgb(bg_hex)
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba_img = img.convert("RGBA")
        bg = Image.new("RGBA", rgba_img.size, (*bg_rgb, 255))
        rgb = Image.alpha_composite(bg, rgba_img).convert("RGB")
    else:
        rgb = img.convert("RGB")
    if not strict and rgb.size != (W, H):
        rgb = ImageOps.pad(rgb, (W, H), method=Image.Resampling.LANCZOS, color=bg_rgb)
    return rgb


def encode_cinema_scene(
    scene: dict,
    engine: GraphicsEngine,
    seg_path: Path,
    log_path: Path,
    n_frames: int,
    fps: int,
    crf: int,
    threads: int,
    spec_dir: Path | None = None,
) -> None:
    """Encode a single cinema_still, static_visual, or motion_clip segment."""
    sid = scene["id"]
    vtype = scene["visual_type"]
    layout = scene.get("layout") or {}
    duration_s = n_frames / max(1, fps)
    asset_path = get_scene_asset_path(scene, spec_dir)
    if asset_path is None:
        raise ValueError(f"Scene {sid}: missing asset path for visual_type={vtype}")

    if vtype == "cinema_still":
        kb = layout.get("ken_burns") or {}
        z0 = float(kb.get("zoom_start", layout.get("zoom_start", 1.00)))
        z1 = float(kb.get("zoom_end", layout.get("zoom_end", 1.08)))
        px0 = float(kb.get("pan_x_start", layout.get("pan_x_start", 0.0)))
        px1 = float(kb.get("pan_x_end", layout.get("pan_x_end", 0.0)))
        py0 = float(kb.get("pan_y_start", layout.get("pan_y_start", 0.0)))
        py1 = float(kb.get("pan_y_end", layout.get("pan_y_end", 0.0)))
        easing = str(kb.get("easing", "linear"))

        src_pil = load_still_rgb(asset_path, max_zoom=max(1.0, z0, z1))
        src_np = np.asarray(src_pil, dtype=np.uint8) if HAS_CV2 else None
        sw, sh = src_pil.size
        scrim_layer = build_scrim_layer(engine, scene, duration_s)

        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
            "-vf", "setsar=1",
            *uniform_h264_flags(fps, crf, threads, tune_still=False),
            str(seg_path),
        ]

        def _frames():
            denom = max(1, n_frames - 1)
            for fi in range(n_frames):
                raw_p = fi / denom
                p = ease_in_out(raw_p) if easing == "ease_in_out" else (ease_out_cubic(raw_p) if easing == "ease_out" else raw_p)
                aff = compute_inverse_affine(
                    sw, sh,
                    z0 + (z1 - z0) * p,
                    px0 + (px1 - px0) * p,
                    py0 + (py1 - py0) * p,
                )
                frame = warp_still_frame(src_pil, src_np, aff)
                if scrim_layer is not None:
                    scrim_layer.composite_into(frame, fi / fps)
                yield frame.tobytes()

        _pipe_frames_to_ffmpeg(cmd, log_path, _frames(), sid)
        return

    if vtype == "static_visual":
        rgb = _load_static_visual_rgb(asset_path, layout)
        scrim_layer = build_scrim_layer(engine, scene, duration_s)
        if scrim_layer is None:
            # Direct FFmpeg -loop 1 avoids piping gigabytes of identical raw RGB frames
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                tmp_png = Path(tf.name)
            try:
                rgb.save(str(tmp_png))
                cmd = [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-loop", "1", "-framerate", str(fps), "-i", str(tmp_png),
                    "-frames:v", str(n_frames),
                    "-vf", "setsar=1",
                    *uniform_h264_flags(fps, crf, threads, tune_still=True),
                    str(seg_path),
                ]
                res = run_cmd(cmd, capture_output=True, text=True)
                if res.returncode != 0:
                    raise RuntimeError(f"FFmpeg static_visual failed on {sid}: {res.stderr[-1200:]}")
            finally:
                tmp_png.unlink(missing_ok=True)
        else:
            base = np.asarray(rgb, dtype=np.uint8)
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
                "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                "-vf", "setsar=1",
                *uniform_h264_flags(fps, crf, threads, tune_still=True),
                str(seg_path),
            ]

            def _frames():
                for fi in range(n_frames):
                    frame = base.copy()
                    scrim_layer.composite_into(frame, fi / fps)
                    yield frame.tobytes()

            _pipe_frames_to_ffmpeg(cmd, log_path, _frames(), sid)
        return

    if vtype == "motion_clip":
        fit = str(layout.get("fit", "cover")).lower()
        loop_mode = str(layout.get("on_short", "clone")).lower()
        clip_start = float(layout.get("start_offset_s", 0.0))
        if fit == "contain":
            vf = (
                f"scale={W}:{H}:force_original_aspect_ratio=decrease,"
                f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,"
                f"fps={fps},setsar=1"
            )
        else:
            vf = (
                f"scale={W}:{H}:force_original_aspect_ratio=increase,"
                f"crop={W}:{H},"
                f"fps={fps},setsar=1"
            )
        cmd = ["ffmpeg", "-y", "-loglevel", "error"]
        if loop_mode == "loop":
            cmd.extend(["-stream_loop", "-1"])
        if clip_start > 0:
            cmd.extend(["-ss", f"{clip_start:.3f}"])
        cmd.extend(["-i", str(asset_path)])
        if loop_mode != "loop":
            vf += f",tpad=stop_mode=clone:stop_duration={duration_s + 2.0:.2f}"
        cmd.extend([
            "-vf", vf,
            "-frames:v", str(n_frames),
            *uniform_h264_flags(fps, crf, threads, tune_still=False),
            str(seg_path),
        ])
        res = run_cmd(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg motion_clip conform failed on {sid}: {res.stderr[-1200:]}")
        return

    raise ValueError(f"Unsupported cinema visual_type: {vtype!r}")


def render_cinema_preview(
    scene: dict,
    engine: GraphicsEngine,
    out_png: Path,
    spec_dir: Path | None = None,
) -> None:
    """Render a single 1920x1080 QA preview PNG for any cinema scene."""
    vtype = scene["visual_type"]
    layout = scene.get("layout") or {}
    duration_s = float(scene.get("duration_s", 6.0))
    asset_path = get_scene_asset_path(scene, spec_dir)
    if asset_path is None:
        raise ValueError(f"Scene {scene.get('id')}: missing cinema asset path.")

    if vtype == "cinema_still":
        kb = layout.get("ken_burns") or {}
        z0 = float(kb.get("zoom_start", layout.get("zoom_start", 1.00)))
        z1 = float(kb.get("zoom_end", layout.get("zoom_end", 1.08)))
        px0 = float(kb.get("pan_x_start", layout.get("pan_x_start", 0.0)))
        px1 = float(kb.get("pan_x_end", layout.get("pan_x_end", 0.0)))
        py0 = float(kb.get("pan_y_start", layout.get("pan_y_start", 0.0)))
        py1 = float(kb.get("pan_y_end", layout.get("pan_y_end", 0.0)))
        src_pil = load_still_rgb(asset_path, max_zoom=max(1.0, z0, z1))
        src_np = np.asarray(src_pil, dtype=np.uint8) if HAS_CV2 else None
        sw, sh = src_pil.size
        aff = compute_inverse_affine(sw, sh, (z0 + z1) * 0.5, (px0 + px1) * 0.5, (py0 + py1) * 0.5)
        frame = warp_still_frame(src_pil, src_np, aff)
        scrim_layer = build_scrim_layer(engine, scene, duration_s)
        if scrim_layer is not None:
            scrim_layer.composite_into(frame, min(duration_s * 0.5, scrim_layer.start_t + 0.8))
        Image.fromarray(frame).save(str(out_png))
        return

    if vtype == "static_visual":
        rgb = _load_static_visual_rgb(asset_path, layout)
        scrim_layer = build_scrim_layer(engine, scene, duration_s)
        if scrim_layer is not None:
            frame = np.asarray(rgb, dtype=np.uint8).copy()
            scrim_layer.composite_into(frame, min(duration_s * 0.5, scrim_layer.start_t + 0.8))
            Image.fromarray(frame).save(str(out_png))
        else:
            rgb.save(str(out_png))
        return

    if vtype == "motion_clip":
        ts = float(layout.get("start_offset_s", 0.0)) + min(1.0, duration_s * 0.25)
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-ss", f"{ts:.3f}", "-i", str(asset_path),
            "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1",
            "-frames:v", "1", str(out_png),
        ]
        res = run_cmd(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not out_png.exists():
            raise RuntimeError(f"Failed to extract motion_clip preview for {scene.get('id')}: {res.stderr[-800:]}")
        return

    raise ValueError(f"Unsupported cinema visual_type: {vtype!r}")
