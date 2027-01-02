"""Internal audio, TTS, lexicon, timing, SRT/MD export, and QA module.

Deliberately depends only on Python stdlib + numpy so audio-only subcommands
(master-audio, verify --srt, synthesize) stay lightweight without loading
Pillow, Matplotlib, or OpenCV.
"""

from __future__ import annotations

import base64
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import wave
from pathlib import Path
from urllib import error as urllib_error
from urllib import request as urllib_request

import numpy as np

SAMPLE_RATE = 24000          # Working rate for raw TTS synthesis
MASTER_SAMPLE_RATE = 48000   # Final mastered stereo output rate
TARGET_LUFS = -16.0
TARGET_TP_DB = -1.5
TARGET_LRA = 11.0
SHORT_CLIP_MIN_S = 3.0
MIN_TIMBRE_VOICED_S = 15.0
TIMBRE_DEADBAND_HZ = 150.0
TIMBRE_MAX_EQ_DB = 2.0

GEMINI_TTS_MODELS = [
    "gemini-2.5-flash-preview-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
]

SCENE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff]")
SRT_TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2}),(\d{3}) --> (\d{2}):(\d{2}):(\d{2}),(\d{3})$")
TTS_MARKUP_RE = re.compile(
    r"(<\s*/?\s*(?:speak|break|phoneme|prosody|say-as|sub|emphasis|voice|audio)\b[^>]*>"
    r"|\[\s*(?:pause|slow|fast|whisper|shout|sigh|laugh|breath)(?:\s*[:=][^\]]*)?\s*\])",
    re.IGNORECASE,
)


# ==============================================================================
# Shared Security, Encoding & CLI Utilities
# ==============================================================================
def ensure_utf8_stdio() -> None:
    """Reconfigure stdout/stderr to UTF-8 on Windows cp1252 terminals."""
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def validate_scene_id(sid) -> str:
    """Ensure scene IDs are safe single-segment filename stems (no traversal/quotes)."""
    if not isinstance(sid, str) or not SCENE_ID_RE.fullmatch(sid) or ".." in sid:
        raise ValueError(
            f"Invalid scene id {sid!r}: must match ^[A-Za-z0-9][A-Za-z0-9._-]*$ and must not contain '..'."
        )
    return sid


def escape_concat_path(path: Path) -> str:
    """Escape a path safely for FFmpeg's concat demuxer on POSIX and Windows."""
    posix = path.resolve().as_posix()
    if "\n" in posix or "\r" in posix:
        raise ValueError(f"Path contains newline characters and cannot be written to concat.txt: {posix!r}")
    return posix.replace("'", "'\\''")


def run_cmd(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    """subprocess.run wrapper enforcing UTF-8 decoding when text=True."""
    if kwargs.get("text"):
        kwargs.setdefault("encoding", "utf-8")
        kwargs.setdefault("errors", "replace")
    return subprocess.run(cmd, **kwargs)


def write_json_output(data: dict, output_path: str) -> None:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Success! Output written to: {out}")


def require_ffmpeg() -> None:
    for binary in ("ffmpeg", "ffprobe"):
        if not shutil.which(binary):
            raise RuntimeError(
                f"Required binary '{binary}' was not found on PATH. "
                "Install FFmpeg (including ffprobe) before running video-lecture."
            )


class RateLimitError(Exception):
    """Raised when a TTS API endpoint exceeds its rate or quota limit (HTTP 429)."""


class FileRateLimiter:
    """Cross-process rate limiter backed by time.monotonic() and a temp state file."""

    def __init__(self, name: str, requests_per_second: float = 0.5):
        self.delay = 1.0 / max(0.05, requests_per_second)
        self._last_mono = 0.0
        self._state_path = Path(tempfile.gettempdir()) / f"video_lecture_rl_{name}.stamp"

    def wait(self) -> None:
        now_mono = time.monotonic()
        elapsed = now_mono - self._last_mono
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        try:
            if self._state_path.exists():
                age = time.time() - self._state_path.stat().st_mtime
                if 0 <= age < self.delay:
                    time.sleep(self.delay - age)
            self._state_path.write_text(str(time.monotonic()), encoding="utf-8")
        except OSError:
            pass
        self._last_mono = time.monotonic()


# ==============================================================================
# Beat Text Normalization & Safe Pronunciation Lexicon
# ==============================================================================
def get_beat_display_text(beat: dict) -> str:
    """Clean display prose for .md scripts and overlays (never raw phonetic TTS)."""
    return str(beat.get("display_text") or beat.get("sub") or "").strip()


def get_beat_sub_text(beat: dict) -> str:
    """Concise subtitle cue text for .srt generation."""
    return str(beat.get("sub") or beat.get("display_text") or "").strip()


def get_beat_tts_text(beat: dict) -> str:
    """Spoken prose sent to TTS (before lexicon override substitution)."""
    return str(beat.get("tts_text") or beat.get("tts") or get_beat_display_text(beat)).strip()


def _has_cjk(text: str) -> bool:
    return bool(CJK_RE.search(text))


def is_cjk_dominant(text: str) -> bool:
    """Return True when CJK characters account for at least 30% of non-space chars."""
    non_space = [ch for ch in text if not ch.isspace()]
    if not non_space:
        return False
    cjk_count = sum(1 for ch in non_space if _has_cjk(ch))
    return (cjk_count / len(non_space)) >= 0.30


def _default_case_sensitive(key: str) -> bool:
    """Treat short all-caps tokens (US, IT, R, AI, SQL) as case-sensitive by default."""
    letters = [c for c in key if c.isalpha()]
    return bool(letters) and all(c.isupper() for c in letters) and len(key) <= 5


def _default_leak_check(key: str, spoken: str) -> bool:
    """Avoid false positives on common lowercase English words like 'sequel' or 'are'."""
    if unicodedata.normalize("NFC", spoken).casefold() == unicodedata.normalize("NFC", key).casefold():
        return False
    if _has_cjk(spoken):
        return True
    stripped = spoken.strip()
    if stripped.isascii() and stripped.isalpha() and stripped.islower() and len(stripped) <= 6:
        return False
    return True


def normalize_lexicon(raw: dict | None) -> dict[str, dict]:
    """Normalize raw lexicon dict into {nfc_key: {spoken, case_sensitive, leak_check}}."""
    if not raw:
        return {}
    if not isinstance(raw, dict):
        raise ValueError("Lexicon must be a JSON object mapping display terms to spoken overrides.")
    out: dict[str, dict] = {}
    for raw_key, val in raw.items():
        key = unicodedata.normalize("NFC", str(raw_key)).strip()
        if not key:
            continue
        if isinstance(val, str):
            spoken = unicodedata.normalize("NFC", val)
            case_sens = _default_case_sensitive(key)
            leak_chk = _default_leak_check(key, spoken)
        elif isinstance(val, dict):
            spoken = unicodedata.normalize("NFC", str(val.get("spoken", "")))
            if not spoken:
                continue
            case_sens = bool(val["case_sensitive"]) if "case_sensitive" in val else _default_case_sensitive(key)
            leak_chk = bool(val["leak_check"]) if "leak_check" in val else _default_leak_check(key, spoken)
        else:
            raise ValueError(f"Invalid lexicon entry for {raw_key!r}: expected string or object.")
        out[key] = {
            "spoken": spoken,
            "case_sensitive": case_sens,
            "leak_check": leak_chk,
        }
    return out


def load_lexicon(meta: dict | None = None, lexicon_path: str | Path | None = None) -> dict[str, dict]:
    """Merge meta.lexicon with an optional external --lexicon JSON file (file overrides meta)."""
    merged: dict[str, dict] = {}
    if meta and meta.get("lexicon"):
        merged.update(normalize_lexicon(meta["lexicon"]))
    if lexicon_path:
        p = Path(lexicon_path)
        if not p.is_file():
            raise FileNotFoundError(f"Lexicon file not found: {p}")
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        merged.update(normalize_lexicon(data))
    return merged


def _build_term_pattern(term: str, case_sensitive: bool) -> str:
    esc = re.escape(term)
    if _has_cjk(term):
        core = esc
    else:
        core = rf"(?<!\w){esc}(?!\w)"
    return core if case_sensitive else rf"(?i:{core})"


def apply_lexicon(text: str, lexicon: dict[str, dict] | None) -> str:
    """Apply pronunciation lexicon in a single non-chaining longest-match-first pass."""
    norm_text = unicodedata.normalize("NFC", text)
    if not lexicon:
        return norm_text

    # Sort descending by key length so e.g. 'OpenAI' always beats 'AI'
    ordered = sorted(lexicon.items(), key=lambda kv: (-len(kv[0]), kv[0]))
    parts = []
    exact_map: dict[str, str] = {}
    ci_map: dict[str, str] = {}
    for idx, (key, entry) in enumerate(ordered):
        gname = f"L{idx}"
        parts.append(f"(?P<{gname}>{_build_term_pattern(key, entry['case_sensitive'])})")
        if entry["case_sensitive"]:
            exact_map[gname] = entry["spoken"]
        else:
            ci_map[gname] = entry["spoken"]

    compiled = re.compile("|".join(parts))

    def _repl(m: re.Match) -> str:
        name = m.lastgroup
        if name is None:
            return m.group(0)
        return exact_map[name] if name in exact_map else ci_map[name]

    return compiled.sub(_repl, norm_text)


# ==============================================================================
# WAV / PCM Utilities
# ==============================================================================
def save_wav(path: Path, pcm_int16: bytes, sr: int = SAMPLE_RATE, channels: int = 1) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_int16)


def save_wav_mono(path: Path, pcm_int16: bytes, sr: int = SAMPLE_RATE) -> None:
    save_wav(path, pcm_int16, sr=sr, channels=1)


def normalize_any_audio_to_wav(
    src_bytes_or_path,
    dst_wav: Path,
    is_raw_l16_24k: bool = False,
    sr: int = SAMPLE_RATE,
    channels: int = 1,
) -> None:
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    if is_raw_l16_24k and isinstance(src_bytes_or_path, (bytes, bytearray)):
        if sr == SAMPLE_RATE and channels == 1:
            save_wav_mono(dst_wav, bytes(src_bytes_or_path), SAMPLE_RATE)
            return
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            tmp_in = Path(tf.name)
        try:
            save_wav_mono(tmp_in, bytes(src_bytes_or_path), SAMPLE_RATE)
            run_cmd(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_in), "-ar", str(sr), "-ac", str(channels), "-c:a", "pcm_s16le", str(dst_wav)],
                check=True,
            )
        finally:
            tmp_in.unlink(missing_ok=True)
        return

    if isinstance(src_bytes_or_path, (bytes, bytearray)):
        if bytes(src_bytes_or_path[:4]) == b"RIFF":
            try:
                with wave.open(io.BytesIO(src_bytes_or_path), "rb") as wf:
                    if wf.getnchannels() == channels and wf.getsampwidth() == 2 and wf.getframerate() == sr:
                        save_wav(dst_wav, wf.readframes(wf.getnframes()), sr=sr, channels=channels)
                        return
            except wave.Error:
                pass
        with tempfile.NamedTemporaryFile(suffix=".audio", delete=False) as tf:
            tf.write(src_bytes_or_path)
            tmp_in = Path(tf.name)
        try:
            run_cmd(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_in), "-ar", str(sr), "-ac", str(channels), "-c:a", "pcm_s16le", str(dst_wav)],
                check=True,
            )
        finally:
            tmp_in.unlink(missing_ok=True)
    else:
        run_cmd(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_bytes_or_path), "-ar", str(sr), "-ac", str(channels), "-c:a", "pcm_s16le", str(dst_wav)],
            check=True,
        )


def load_pcm_float(path: Path) -> np.ndarray:
    """Backward-compatible mono float32 loader (returns samples only)."""
    arr, _ = load_pcm_mono(path)
    return arr


def load_pcm_mono(path: Path) -> tuple[np.ndarray, int]:
    """Read mono or stereo 16-bit PCM WAV and return (mono_float32, sample_rate)."""
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sw != 2:
        raise ValueError(f"Expected 16-bit PCM WAV at {path}, got {sw * 8}-bit.")
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    return data, sr


def load_pcm_int16(path: Path) -> tuple[np.ndarray, int, int]:
    """Read 16-bit PCM WAV and return (int16_2d [samples, channels], sr, channels)."""
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sw != 2:
        raise ValueError(f"Expected 16-bit PCM WAV at {path}, got {sw * 8}-bit.")
    data = np.frombuffer(raw, dtype=np.int16).reshape(-1, ch)
    return data, sr, ch


def apply_edge_fades_int16(samples: np.ndarray, sr: int, fade_s: float = 0.015) -> np.ndarray:
    """Apply short linear fade-in/fade-out on [N, C] int16 array to eliminate clicks."""
    fade = int(round(sr * fade_s))
    if fade <= 1 or samples.shape[0] <= fade * 2:
        return samples
    out = samples.astype(np.float32, copy=True)
    ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None]
    out[:fade] *= ramp
    out[-fade:] *= ramp[::-1]
    return np.clip(np.rint(out), -32768, 32767).astype(np.int16)


def trim_silence(arr: np.ndarray, sr: int = SAMPLE_RATE, thresh: float = 0.008, pad_s: float = 0.12) -> np.ndarray:
    win = int(sr * 0.02)
    if len(arr) < win * 4:
        return arr
    n_win = len(arr) // win
    rms = np.sqrt(np.mean(arr[: n_win * win].reshape(n_win, win) ** 2, axis=1))
    voiced = np.where(rms > thresh)[0]
    if len(voiced) == 0:
        return arr
    start = max(0, int(voiced[0]) * win - int(pad_s * sr))
    end = min(len(arr), (int(voiced[-1]) + 1) * win + int(pad_s * sr))
    return arr[start:end]


# ==============================================================================
# Audio Mastering (Two-Pass -16.0 LUFS + Guarded Opt-In Spectral-Tilt EQ)
# ==============================================================================
def _parse_loudnorm_json(stderr_text: str) -> dict | None:
    """Extract the last JSON measurement object emitted by FFmpeg loudnorm."""
    end = stderr_text.rfind("}")
    if end == -1:
        return None
    start = stderr_text.rfind("{", 0, end)
    if start == -1:
        return None
    try:
        data = json.loads(stderr_text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _safe_float(val) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return float("nan")


def measure_loudness(
    wav_path: Path,
    target_lufs: float = TARGET_LUFS,
    target_tp: float = TARGET_TP_DB,
    target_lra: float = TARGET_LRA,
    sr: int = MASTER_SAMPLE_RATE,
    channels: int = 2,
) -> dict:
    """Run FFmpeg loudnorm Pass 1 analysis and return parsed loudness metrics."""
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-nostats",
        "-i", str(wav_path),
        "-ar", str(sr), "-ac", str(channels),
        "-af", f"loudnorm=I={target_lufs}:TP={target_tp}:LRA={target_lra}:print_format=json",
        "-f", "null", "-",
    ]
    res = run_cmd(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg loudness measurement failed on {wav_path}: {res.stderr[-600:]}")
    raw = _parse_loudnorm_json(res.stderr) or {}
    return {
        "input_i": _safe_float(raw.get("input_i")),
        "input_tp": _safe_float(raw.get("input_tp")),
        "input_lra": _safe_float(raw.get("input_lra")),
        "input_thresh": _safe_float(raw.get("input_thresh")),
        "target_offset": _safe_float(raw.get("target_offset")),
    }


def compute_voiced_centroid(
    arr: np.ndarray,
    sr: int,
    frame_s: float = 0.04,
    rms_thresh: float = 0.015,
) -> tuple[float | None, float]:
    """Compute energy-weighted spectral centroid (Hz) over voiced-only Hann frames.

    Returns (centroid_hz_or_none, voiced_duration_s).
    """
    win = max(64, int(round(sr * frame_s)))
    if len(arr) < win:
        return None, 0.0
    n_frames = len(arr) // win
    frames = arr[: n_frames * win].reshape(n_frames, win)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    voiced_mask = rms > rms_thresh
    voiced_count = int(np.sum(voiced_mask))
    voiced_dur_s = voiced_count * (win / sr)
    if voiced_count == 0:
        return None, 0.0

    voiced = frames[voiced_mask]
    window = np.hanning(win).astype(np.float32)
    spec = np.abs(np.fft.rfft(voiced * window, axis=1))
    freqs = np.fft.rfftfreq(win, d=1.0 / sr)
    mag_sum = np.sum(spec, axis=1) + 1e-12
    frame_centroids = np.sum(spec * freqs[None, :], axis=1) / mag_sum
    # Weight slightly by frame energy so near-threshold frames do not dominate
    weights = rms[voiced_mask]
    centroid = float(np.sum(frame_centroids * weights) / (np.sum(weights) + 1e-12))
    return centroid, round(voiced_dur_s, 3)


def compute_timbre_eq_gains(
    scene_items: list[dict],
    deadband_hz: float = TIMBRE_DEADBAND_HZ,
    max_eq_db: float = TIMBRE_MAX_EQ_DB,
    min_voiced_s: float = MIN_TIMBRE_VOICED_S,
) -> dict[str, dict]:
    """Compute guarded high-shelf EQ gains grouped strictly by speaker."""
    by_speaker: dict[str, list[dict]] = {}
    for item in scene_items:
        spk = str(item.get("speaker") or "narrator")
        by_speaker.setdefault(spk, []).append(item)

    results: dict[str, dict] = {}
    for spk, items in by_speaker.items():
        eligible = [
            it for it in items
            if it.get("centroid_hz") is not None and (it.get("voiced_dur_s") or 0.0) >= min_voiced_s
        ]
        if len(eligible) < 2:
            for it in items:
                results[it["id"]] = {
                    "gain_db": 0.0,
                    "reason": "skipped_insufficient_voiced_group",
                }
            continue
        median_c = float(np.median([it["centroid_hz"] for it in eligible]))
        for it in items:
            c = it.get("centroid_hz")
            vd = it.get("voiced_dur_s") or 0.0
            if c is None or vd < min_voiced_s:
                results[it["id"]] = {"gain_db": 0.0, "reason": f"skipped_voiced_lt_{min_voiced_s}s"}
                continue
            if abs(c - median_c) <= deadband_hz:
                results[it["id"]] = {"gain_db": 0.0, "reason": "within_deadband"}
                continue
            raw_db = math.log2(max(1.0, median_c) / max(1.0, c)) * 3.0
            gain_db = max(-max_eq_db, min(max_eq_db, round(raw_db, 2)))
            results[it["id"]] = {
                "gain_db": gain_db,
                "reason": "applied",
                "speaker_median_hz": round(median_c, 1),
            }
    return results


def _is_loudnorm_linear_safe(stats: dict, dur_s: float) -> bool:
    if dur_s < SHORT_CLIP_MIN_S:
        return False
    req = ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
    if not all(math.isfinite(stats.get(k, float("nan"))) for k in req):
        return False
    if stats["input_i"] <= -60.0:
        return False
    gain_needed = TARGET_LUFS - stats["input_i"]
    if stats["input_tp"] + gain_needed > TARGET_TP_DB:
        return False
    if stats["input_lra"] > TARGET_LRA:
        return False
    return True


def master_scene_wav(
    src_wav: Path,
    dst_wav: Path,
    timbre_eq_db: float = 0.0,
    target_lufs: float = TARGET_LUFS,
    target_tp: float = TARGET_TP_DB,
    target_lra: float = TARGET_LRA,
    sr: int = MASTER_SAMPLE_RATE,
    channels: int = 2,
) -> dict:
    """Master one scene WAV to 48 kHz stereo -16.0 LUFS with safe short-clip fallback.

    Order of operations: optional high-shelf EQ -> two-pass linear loudnorm
    (or measured static gain + peak limiter with level=false) -> 15 ms edge fades.
    """
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    arr_mono, arr_sr = load_pcm_mono(src_wav)
    dur_s = len(arr_mono) / max(1, arr_sr)
    short_clip = dur_s < SHORT_CLIP_MIN_S

    with tempfile.NamedTemporaryFile(suffix="_eq.wav", delete=False) as tf_eq:
        eq_wav = Path(tf_eq.name)
    try:
        if abs(timbre_eq_db) >= 0.15:
            eq_filter = f"highshelf=f=2200:g={timbre_eq_db:.2f}:width_type=q:width=0.7"
            run_cmd(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(src_wav),
                    "-af", eq_filter, "-ar", str(sr), "-ac", str(channels), "-c:a", "pcm_s16le", str(eq_wav),
                ],
                check=True,
            )
            work_in = eq_wav
        else:
            work_in = src_wav

        stats = measure_loudness(work_in, target_lufs, target_tp, target_lra, sr=sr, channels=channels)
        if _is_loudnorm_linear_safe(stats, dur_s):
            af = (
                f"loudnorm=I={target_lufs}:TP={target_tp}:LRA={target_lra}"
                f":measured_I={stats['input_i']:.2f}"
                f":measured_LRA={stats['input_lra']:.2f}"
                f":measured_TP={stats['input_tp']:.2f}"
                f":measured_thresh={stats['input_thresh']:.2f}"
                f":offset={stats['target_offset']:.2f}"
                f":linear=true:print_format=summary"
            )
            mode = "loudnorm_linear_2pass"
        else:
            if math.isfinite(stats["input_i"]) and stats["input_i"] > -60.0:
                delta_db = target_lufs - stats["input_i"]
                mode = "static_gain_limiter_short" if short_clip else "static_gain_limiter_nonlinear"
            else:
                rms = float(np.sqrt(np.mean(arr_mono ** 2))) + 1e-8
                # Approximate -19 dBFS RMS speech target when BS.1770 gating returns -inf
                delta_db = 20.0 * math.log10(0.112 / rms)
                mode = "rms_gain_limiter_fallback"
            delta_db = max(-12.0, min(18.0, delta_db))
            # level=false prevents FFmpeg alimiter from auto-normalizing back to 0 dBFS
            limit_lin = 10.0 ** (target_tp / 20.0)
            af = f"volume={delta_db:.2f}dB,alimiter=limit={limit_lin:.4f}:attack=5:release=50:level=false"

        run_cmd(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(work_in),
                "-af", af, "-ar", str(sr), "-ac", str(channels), "-c:a", "pcm_s16le", str(dst_wav),
            ],
            check=True,
        )
    finally:
        eq_wav.unlink(missing_ok=True)

    pcm_i16, out_sr, out_ch = load_pcm_int16(dst_wav)
    faded = apply_edge_fades_int16(pcm_i16, out_sr, fade_s=0.015)
    save_wav(dst_wav, faded.tobytes(), sr=out_sr, channels=out_ch)

    final_stats = measure_loudness(dst_wav, target_lufs, target_tp, target_lra, sr=sr, channels=channels)
    measured_i = final_stats["input_i"] if math.isfinite(final_stats["input_i"]) else None
    out_dur_s = faded.shape[0] / max(1, out_sr)
    return {
        "duration_s": round(out_dur_s, 3),
        "short_clip": short_clip,
        "mastering_mode": mode,
        "timbre_eq_db": round(timbre_eq_db, 2),
        "measured_lufs": round(measured_i, 2) if measured_i is not None else None,
        "measured_tp_db": round(final_stats["input_tp"], 2) if math.isfinite(final_stats["input_tp"]) else None,
    }


def prepare_scene_audio_wav(
    raw_wav: Path,
    trimmed_wav: Path,
    tempo: float = 1.0,
) -> tuple[np.ndarray, int, float | None, float]:
    """Trim silence, apply optional tempo polish, write prepared mono WAV, and measure centroid."""
    arr, sr = load_pcm_mono(raw_wav)
    arr = trim_silence(arr, sr=sr)
    save_wav_mono(trimmed_wav, (np.clip(arr, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes(), sr=sr)

    if abs(tempo - 1.0) > 0.01:
        tempo_tag = int(round(tempo * 100))
        tempo_wav = trimmed_wav.with_name(f"{trimmed_wav.stem}_t{tempo_tag}.wav")
        run_cmd(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(trimmed_wav),
                "-filter:a", f"atempo={tempo:.4f}",
                "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(tempo_wav),
            ],
            check=True,
        )
        arr, sr = load_pcm_mono(tempo_wav)
        arr = trim_silence(arr, sr=sr)
        save_wav_mono(trimmed_wav, (np.clip(arr, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes(), sr=sr)
        tempo_wav.unlink(missing_ok=True)

    centroid, voiced_dur = compute_voiced_centroid(arr, sr)
    return arr, sr, centroid, voiced_dur


# ==============================================================================
# Multi-Provider Rate-Limited TTS Clients
# ==============================================================================
class GeminiTTSProvider:
    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
    RPS = 0.5

    def __init__(self, api_key: str, voice: str = "Aoede", style_prompt: str = ""):
        self.api_key = api_key
        self.voice = voice or "Aoede"
        self.style_prompt = style_prompt or ""
        self.limiter = FileRateLimiter("gemini_tts", self.RPS)
        self.model_idx = 0

    def _call_model(self, model: str, text: str, retries: int = 3) -> tuple[bytes, bool]:
        url_clean = f"{self.BASE_URL}/{model}:generateContent"
        payload = json.dumps({
            "contents": [{"parts": [{"text": self.style_prompt + text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.voice}}},
            },
        }).encode("utf-8")

        for attempt in range(retries):
            self.limiter.wait()
            req = urllib_request.Request(
                url_clean,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": self.api_key,
                },
            )
            try:
                with urllib_request.urlopen(req, timeout=90) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    inline = body["candidates"][0]["content"]["parts"][0]["inlineData"]
                    mime = inline.get("mimeType", "").lower()
                    raw_bytes = base64.b64decode(inline["data"])
                    is_l16 = ("l16" in mime or "pcm" in mime) and raw_bytes[:4] != b"RIFF"
                    return raw_bytes, is_l16
            except urllib_error.HTTPError as e:
                err_txt = ""
                try:
                    err_txt = e.read().decode("utf-8", errors="replace")[:800]
                except OSError:
                    err_txt = str(e.reason)
                if e.code == 429:
                    if "per day" in err_txt.lower() or "limit: 0" in err_txt.lower() or attempt == retries - 1:
                        raise RateLimitError(
                            f"HTTP 429 from {url_clean} (rate limit {self.RPS} req/s): {err_txt}"
                        ) from e
                    wait = 2 ** (attempt + 1)
                    print(f"Rate limited (429) on {model}, retrying in {wait}s...", file=sys.stderr)
                    time.sleep(wait)
                    continue
                if e.code >= 500:
                    if attempt == retries - 1:
                        raise RuntimeError(f"Server error HTTP {e.code} from {url_clean}: {err_txt}") from e
                    wait = 2 ** (attempt + 1)
                    print(f"Server error {e.code} on {model}, retrying in {wait}s...", file=sys.stderr)
                    time.sleep(wait)
                    continue
                raise RuntimeError(f"HTTP {e.code} from {url_clean}: {err_txt}") from e
            except urllib_error.URLError as e:
                if attempt == retries - 1:
                    raise RuntimeError(f"Network error contacting {url_clean}: {e}") from e
                time.sleep(2 ** attempt)
        raise RuntimeError(f"Exhausted retries on {url_clean}")

    def synthesize_to_wav(self, text: str, dst_wav: Path) -> str:
        last_err = None
        while self.model_idx < len(GEMINI_TTS_MODELS):
            model = GEMINI_TTS_MODELS[self.model_idx]
            try:
                audio_bytes, is_l16 = self._call_model(model, text)
                normalize_any_audio_to_wav(audio_bytes, dst_wav, is_raw_l16_24k=is_l16)
                return model
            except RateLimitError as e:
                last_err = e
                print(f"Quota reached on {model}; rotating to next Gemini TTS checkpoint...", file=sys.stderr)
                self.model_idx += 1
        raise RateLimitError(f"All Gemini TTS checkpoints exhausted: {last_err}")


class OpenAITTSProvider:
    URL = "https://api.openai.com/v1/audio/speech"
    RPS = 1.0

    def __init__(self, api_key: str, voice: str = "nova", style_prompt: str = ""):
        self.api_key = api_key
        openai_voices = {"alloy", "ash", "ballad", "coral", "echo", "fable", "onyx", "nova", "sage", "shimmer", "verse"}
        self.voice = voice if voice in openai_voices else "nova"
        self.instructions = style_prompt or ""
        self.limiter = FileRateLimiter("openai_tts", self.RPS)

    def synthesize_to_wav(self, text: str, dst_wav: Path) -> str:
        payload_dict = {
            "model": "gpt-4o-mini-tts",
            "voice": self.voice,
            "input": text,
            "response_format": "wav",
        }
        if self.instructions:
            payload_dict["instructions"] = self.instructions
        payload = json.dumps(payload_dict).encode("utf-8")

        for attempt in range(3):
            self.limiter.wait()
            req = urllib_request.Request(
                self.URL,
                data=payload,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
            )
            try:
                with urllib_request.urlopen(req, timeout=90) as resp:
                    normalize_any_audio_to_wav(resp.read(), dst_wav)
                    return "gpt-4o-mini-tts"
            except urllib_error.HTTPError as e:
                body = e.read().decode("utf-8", errors="replace")[:800]
                if e.code == 429:
                    if attempt == 2:
                        raise RateLimitError(f"HTTP 429 from {self.URL} ({self.RPS} req/s): {body}") from e
                    time.sleep(2 ** (attempt + 1))
                    continue
                if e.code >= 500 and attempt < 2:
                    time.sleep(2 ** (attempt + 1))
                    continue
                raise RuntimeError(f"HTTP {e.code} from {self.URL}: {body}") from e
        raise RuntimeError(f"Failed OpenAI TTS request to {self.URL}")


class EdgeTTSProvider:
    def __init__(self, voice: str = "en-US-AriaNeural"):
        self.bin = shutil.which("edge-tts")
        if not self.bin:
            raise RuntimeError("edge-tts binary not found on PATH.")
        self.voice = voice if "-" in str(voice) else "en-US-AriaNeural"
        self.limiter = FileRateLimiter("edge_tts", 1.0)

    def synthesize_to_wav(self, text: str, dst_wav: Path) -> str:
        self.limiter.wait()
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
            tmp_mp3 = Path(tf.name)
        try:
            res = run_cmd(
                [self.bin, "--voice", self.voice, "--text", text, "--write-media", str(tmp_mp3)],
                capture_output=True, text=True, timeout=60,
            )
            if res.returncode != 0:
                raise RuntimeError(f"edge-tts failed (exit {res.returncode}): {res.stderr.strip()[:500]}")
            normalize_any_audio_to_wav(tmp_mp3, dst_wav)
            return f"edge-tts:{self.voice}"
        finally:
            tmp_mp3.unlink(missing_ok=True)


def resolve_tts_provider(provider_arg: str, voice: str, style_prompt: str, wav_dir: str | None = None):
    if provider_arg == "wav-dir":
        if not wav_dir or not Path(wav_dir).exists():
            raise RuntimeError("--wav-dir must point to an existing directory of <scene_id>.wav files.")
        return ("wav-dir", Path(wav_dir))
    if provider_arg in ("auto", "gemini") and os.environ.get("GEMINI_API_KEY"):
        return ("gemini", GeminiTTSProvider(os.environ["GEMINI_API_KEY"], voice=voice or "Aoede", style_prompt=style_prompt))
    if provider_arg in ("auto", "openai") and os.environ.get("OPENAI_API_KEY"):
        return ("openai", OpenAITTSProvider(os.environ["OPENAI_API_KEY"], voice=voice or "nova", style_prompt=style_prompt))
    if provider_arg in ("auto", "edge-tts") and shutil.which("edge-tts"):
        return ("edge-tts", EdgeTTSProvider(voice=voice or "en-US-AriaNeural"))
    raise RuntimeError(
        f"No usable TTS backend available for --provider={provider_arg}. "
        "Set GEMINI_API_KEY, set OPENAI_API_KEY, install edge-tts, or pass --provider wav-dir --wav-dir <folder>."
    )


# ==============================================================================
# Timing, Formatting, Wrapping & SRT/MD Generation
# ==============================================================================
def fmt_srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    h = ms // 3600000; ms %= 3600000
    m = ms // 60000;   ms %= 60000
    s = ms // 1000;    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def fmt_mmss(sec: float) -> str:
    total = max(0, int(round(sec)))
    return f"{total // 60:02d}:{total % 60:02d}"


def _parse_srt_ms(h: str, m: str, s: str, ms: str) -> int:
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms)


def find_pause_boundaries(arr: np.ndarray, beats: list[dict], sr: int = SAMPLE_RATE) -> list[tuple[float, float]]:
    """Snap beat boundaries to RMS silence valleys while guaranteeing strict monotonicity."""
    dur = len(arr) / max(1, sr)
    n_beats = len(beats)
    if n_beats <= 1:
        return [(0.0, round(dur, 3))]

    weights = []
    for b in beats:
        t = get_beat_tts_text(b)
        weights.append(max(1, len(t) + t.count(".") * 12 + t.count(";") * 10 + t.count(":") * 8 + t.count(",") * 4))
    total_w = max(1, sum(weights))

    hop = max(1, int(sr * 0.01))
    n_frames = len(arr) // hop
    if n_frames > 0:
        energy = np.sqrt(np.mean(arr[: n_frames * hop].reshape(n_frames, hop) ** 2, axis=1))
        smooth = np.convolve(energy, np.ones(min(15, n_frames)) / min(15, n_frames), mode="same")
    else:
        smooth = np.zeros(1, dtype=np.float32)

    # Adaptive minimum spacing prevents inverted cuts on short or skewed beats
    min_gap = min(1.2, dur / max(1.0, n_beats * 2.5))
    cuts = [0.0]
    cum = 0.0
    for i in range(n_beats - 1):
        cum += weights[i]
        remaining = n_beats - 1 - i
        expected_t = dur * (cum / total_w)
        hard_lo = cuts[-1] + min_gap
        hard_hi = dur - remaining * min_gap
        if hard_hi <= hard_lo:
            best_t = (hard_lo + hard_hi) * 0.5
        else:
            lo_t = max(hard_lo, expected_t - 2.4)
            hi_t = min(hard_hi, expected_t + 2.4)
            if hi_t > lo_t and n_frames > 1:
                lo_f = max(0, min(len(smooth) - 1, int(lo_t / 0.01)))
                hi_f = max(lo_f + 1, min(len(smooth), int(hi_t / 0.01) + 1))
                seg = smooth[lo_f:hi_f]
                times = np.arange(lo_f, hi_f) * 0.01
                best_t = float(times[int(np.argmin(seg + 0.004 * np.abs(times - expected_t)))])
            else:
                best_t = expected_t
            best_t = max(hard_lo, min(hard_hi, best_t))
        if best_t <= cuts[-1]:
            best_t = min(dur, cuts[-1] + 0.001)
        cuts.append(best_t)
    cuts.append(dur)

    spans = []
    for i in range(n_beats):
        s_t = round(cuts[i], 3)
        e_t = round(max(s_t + 0.001 if dur > n_beats * 0.001 else s_t, cuts[i + 1]), 3)
        spans.append((s_t, e_t))
    return spans


def _wrap_cjk(text: str, max_chars: int = 22) -> str:
    clean = "".join(text.split())
    if len(clean) <= max_chars:
        return clean
    if len(clean) <= max_chars * 2:
        # Prefer punctuation near midpoint
        mid = len(clean) // 2
        best = -1
        for sep in ("。", "！", "？", "；", "：", "，", "、"):
            pos = clean.find(sep, max(1, mid - 5), min(len(clean) - 1, mid + 6))
            if pos != -1:
                best = pos + 1
                break
        if best == -1 or best > max_chars or (len(clean) - best) > max_chars:
            best = min(max_chars, max(len(clean) - max_chars, mid))
        return f"{clean[:best]}\n{clean[best:]}"
    return f"{clean[:max_chars]}\n{clean[max_chars:max_chars * 2]}"


def wrap_sub(text: str, max_chars: int | None = None) -> str:
    """Wrap subtitle text to <= 2 lines, respecting Latin (58) and CJK (22) bounds."""
    s = " ".join(text.strip().split())
    if not s:
        return ""
    if is_cjk_dominant(s):
        return _wrap_cjk(s, max_chars or 22)

    limit = max_chars or 58
    words = s.split()
    lines, cur, cur_len = [], [], 0
    for w in words:
        add = len(w) + (1 if cur else 0)
        if cur_len + add > limit and cur:
            lines.append(" ".join(cur))
            cur, cur_len = [w], len(w)
        else:
            cur.append(w)
            cur_len += add
    if cur:
        lines.append(" ".join(cur))
    if len(lines) <= 2:
        return "\n".join(lines)
    # Try a balanced 2-line split that respects the limit if possible
    best_idx = None
    best_diff = 10 ** 9
    for k in range(1, len(words)):
        l1 = " ".join(words[:k])
        l2 = " ".join(words[k:])
        if len(l1) <= limit and len(l2) <= limit:
            diff = abs(len(l1) - len(l2))
            if diff < best_diff:
                best_diff = diff
                best_idx = k
    if best_idx is not None:
        return " ".join(words[:best_idx]) + "\n" + " ".join(words[best_idx:])
    return "\n".join(lines[:2])


def _split_chunk_list(text: str) -> list[str]:
    """Split a long subtitle beat into chunks that each fit cleanly in <= 2 wrapped lines."""
    s = " ".join(text.strip().split())
    if not s:
        return []
    cjk = is_cjk_dominant(s)
    max_line = 22 if cjk else 58
    max_cue = 44 if cjk else 115

    if len(s) <= max_cue and len(wrap_sub(s, max_line).splitlines()) <= 2:
        wrapped = wrap_sub(s, max_line)
        if all(len(ln) <= max_line for ln in wrapped.splitlines()):
            return [s]

    chunks: list[str] = []
    remaining = s
    while remaining:
        if len(remaining) <= max_cue:
            wrapped = wrap_sub(remaining, max_line)
            if len(wrapped.splitlines()) <= 2 and all(len(ln) <= max_line for ln in wrapped.splitlines()):
                chunks.append(remaining)
                break

        target = min(len(remaining) - 1, max_cue)
        split_at = -1
        if cjk:
            for sep in ("。", "！", "？", "；", "：", "，", "、"):
                pos = remaining.rfind(sep, max(1, target // 2), target + 1)
                if pos != -1:
                    split_at = pos + 1
                    break
            if split_at == -1:
                split_at = max(1, target)
        else:
            for sep in (". ", "! ", "? ", "; ", ": ", ", "):
                pos = remaining.rfind(sep, max(1, target // 2), target + 1)
                if pos != -1:
                    split_at = pos + len(sep)
                    break
            if split_at == -1:
                pos = remaining.rfind(" ", 1, target + 1)
                split_at = pos + 1 if pos != -1 else max(1, target)

        head = remaining[:split_at].strip()
        tail = remaining[split_at:].strip()
        if not head:
            head = remaining[:max(1, target)]
            tail = remaining[len(head):].strip()
        # Guard against single oversized chunk exceeding wrapped line limit
        while len(head) > max_line and len(wrap_sub(head, max_line).splitlines()) == 2 and any(len(ln) > max_line for ln in wrap_sub(head, max_line).splitlines()):
            if cjk:
                cut = max(1, len(head) - 1)
            else:
                cut = head.rfind(" ", 1, len(head))
                if cut == -1:
                    break
            tail = (head[cut:].strip() + " " + tail).strip() if not cjk else head[cut:] + tail
            head = head[:cut].strip()
        chunks.append(head)
        remaining = tail
    return [c for c in chunks if c]


def split_sub_cues(text: str, start_s: float, end_s: float, gap_s: float = 0.05) -> list[tuple[float, float, str]]:
    """Split a beat subtitle into monotonic, non-overlapping, bounded SRT cues."""
    chunks = _split_chunk_list(text)
    if not chunks:
        return []
    total_dur = max(0.05 * len(chunks), end_s - start_s)
    weights = [max(1, len(c)) for c in chunks]
    total_w = sum(weights)

    cues: list[tuple[float, float, str]] = []
    cur = start_s
    for i, (chunk, w) in enumerate(zip(chunks, weights)):
        share = total_dur * (w / total_w)
        nxt_raw = start_s + total_dur if i == len(chunks) - 1 else cur + share
        cue_end = max(cur + 0.05, nxt_raw - gap_s)
        cues.append((round(cur, 3), round(cue_end, 3), wrap_sub(chunk)))
        cur = max(cue_end, nxt_raw)
    return cues


def write_srt(entries: list[tuple[int, float, float, str]], srt_path: Path) -> None:
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    with open(srt_path, "w", encoding="utf-8", newline="\n") as sf:
        for idx_s, s_t, e_t, txt in entries:
            sf.write(f"{idx_s}\n{fmt_srt_time(s_t)} --> {fmt_srt_time(e_t)}\n{txt}\n\n")


def write_script_md(
    meta: dict,
    scenes_spec: list[dict],
    timeline: list[dict],
    total_duration_s: float,
    script_md: Path,
) -> None:
    """Write clean display-text Markdown script (never raw tts/phonetic overrides)."""
    script_md.parent.mkdir(parents=True, exist_ok=True)
    title = meta.get("title") or (scenes_spec[0].get("title", "Lecture") if scenes_spec else "Lecture")
    md_lines = [
        f"# Lecture Script: {title}",
        "",
        f"**Course:** {meta.get('course', '')}  ",
        f"**Locale:** {meta.get('language', 'en')}  ",
        f"**Total duration:** {fmt_mmss(total_duration_s)} ({total_duration_s:.1f} s)  ",
        "",
        "## Scene index",
        "",
        "| Scene | Start | End | Duration | Topic | Visuals |",
        "| :--- | :---: | :---: | :---: | :--- | :--- |",
    ]
    for sc_t in timeline:
        md_lines.append(
            f"| {sc_t['id']} | {fmt_mmss(sc_t['start_s'])} | {fmt_mmss(sc_t['end_s'])} "
            f"| {sc_t['duration_s']:.1f} s | {sc_t['title']} | {sc_t.get('visual_type', '')} |"
        )
    md_lines.extend(["", "## Full narration by scene", ""])
    for sc_t, sc_s in zip(timeline, scenes_spec):
        md_lines.append(f"### {sc_t['id']} ({fmt_mmss(sc_t['start_s'])}–{fmt_mmss(sc_t['end_s'])}): {sc_t['title']}")
        md_lines.append("")
        for bt_i, bs_i in zip(sc_t["beats"], sc_s["beats"]):
            clean_txt = get_beat_display_text(bs_i)
            md_lines.append(f"- **[{fmt_mmss(bt_i['abs_start'])}]** {clean_txt}")
        md_lines.append("")
    script_md.write_text("\n".join(md_lines), encoding="utf-8", newline="\n")


# ==============================================================================
# Pre-Delivery QA Linters (SRT, Zero-Leak, Loudness Spread)
# ==============================================================================
def lint_srt(srt_path: Path) -> dict:
    """Strictly validate UTF-8 SRT monotonicity, overlap, line count, and length bounds."""
    if not srt_path.exists() or srt_path.stat().st_size == 0:
        return {"passed": False, "cue_count": 0, "errors": [f"SRT file missing or empty: {srt_path}"], "warnings": []}

    raw = srt_path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    blocks = [b.strip() for b in re.split(r"\n{2,}", raw.strip()) if b.strip()]
    errors: list[str] = []
    warnings: list[str] = []
    prev_end_ms = -1
    cue_count = 0

    for b_i, block in enumerate(blocks, start=1):
        lines = block.split("\n")
        if len(lines) < 3:
            errors.append(f"Cue block {b_i}: fewer than 3 lines.")
            continue
        if not lines[0].strip().isdigit():
            errors.append(f"Cue block {b_i}: invalid sequence index {lines[0]!r}.")
        else:
            cue_idx = int(lines[0].strip())
            if cue_idx != b_i:
                warnings.append(f"Cue block {b_i}: sequence index is {cue_idx} (expected {b_i}).")
        m = SRT_TIME_RE.match(lines[1].strip())
        if not m:
            errors.append(f"Cue {b_i}: malformed timestamp line {lines[1]!r}.")
            continue
        start_ms = _parse_srt_ms(*m.groups()[:4])
        end_ms = _parse_srt_ms(*m.groups()[4:])
        if end_ms <= start_ms:
            errors.append(f"Cue {b_i}: non-positive duration ({lines[1].strip()}).")
        if prev_end_ms >= 0 and start_ms < prev_end_ms:
            errors.append(f"Cue {b_i}: overlaps previous cue (starts at {start_ms} ms < prev end {prev_end_ms} ms).")
        prev_end_ms = end_ms
        cue_count += 1

        text_lines = lines[2:]
        if len(text_lines) > 2:
            errors.append(f"Cue {b_i}: {len(text_lines)} lines (max 2).")
        joined = " ".join(text_lines)
        cjk = is_cjk_dominant(joined)
        line_lim = 22 if cjk else 58
        cue_lim = 44 if cjk else 115
        for ln_i, ln in enumerate(text_lines, start=1):
            if len(ln) > line_lim:
                errors.append(f"Cue {b_i} line {ln_i}: {len(ln)} chars exceeds {line_lim} ({'CJK' if cjk else 'Latin'}).")
        total_chars = sum(len(ln) for ln in text_lines)
        if total_chars > cue_lim:
            errors.append(f"Cue {b_i}: {total_chars} total chars exceeds {cue_lim} ({'CJK' if cjk else 'Latin'}).")

    if cue_count == 0:
        errors.append("SRT contains zero valid cues.")
    return {"passed": len(errors) == 0, "cue_count": cue_count, "errors": errors, "warnings": warnings}


def check_zero_leak(sources: dict[str, str], lexicon: dict[str, dict] | None = None) -> dict:
    """Scan .srt, .md, and overlay texts for TTS markup or leaked phonetic overrides."""
    errors: list[str] = []
    skipped_terms: list[str] = []

    lex_patterns: list[tuple[str, str, re.Pattern]] = []
    for key, entry in (lexicon or {}).items():
        if not entry.get("leak_check", False):
            skipped_terms.append(entry["spoken"])
            continue
        spoken = entry["spoken"].strip()
        if not spoken:
            continue
        pat_str = _build_term_pattern(spoken, case_sensitive=False)
        lex_patterns.append((key, spoken, re.compile(pat_str)))

    for label, text in sources.items():
        if not text:
            continue
        norm = unicodedata.normalize("NFC", text)
        for m in TTS_MARKUP_RE.finditer(norm):
            errors.append(f"Zero-leak [{label}]: TTS control token detected: {m.group(0)!r}")
        for key, spoken, pat in lex_patterns:
            if pat.search(norm):
                errors.append(f"Zero-leak [{label}]: phonetic override {spoken!r} (for {key!r}) leaked into output.")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "skipped_common_terms": sorted(set(skipped_terms)),
    }


def check_loudness_spread(
    timings: dict,
    target_lufs: float = TARGET_LUFS,
    max_spread_lu: float = 1.0,
) -> dict:
    """Verify per-scene integrated loudness stays tightly clustered around -16.0 LUFS."""
    errors: list[str] = []
    warnings: list[str] = []
    measured: list[tuple[str, float]] = []

    for sc in timings.get("scenes", []):
        sid = sc.get("id", "unknown")
        val = sc.get("measured_lufs")
        if sc.get("short_clip"):
            warnings.append(f"Scene {sid}: short clip (< {SHORT_CLIP_MIN_S}s); excluded from BS.1770 LUFS spread check.")
            continue
        if val is None or not math.isfinite(float(val)):
            warnings.append(f"Scene {sid}: missing finite measured_lufs.")
            continue
        measured.append((sid, float(val)))

    if not measured:
        return {
            "passed": True,
            "scene_count_checked": 0,
            "spread_lu": 0.0,
            "max_target_error_lu": 0.0,
            "errors": errors,
            "warnings": warnings,
        }

    vals = [v for _, v in measured]
    spread = round(max(vals) - min(vals), 2)
    max_err = round(max(abs(v - target_lufs) for v in vals), 2)
    if spread > max_spread_lu:
        errors.append(f"Loudness spread across scenes is {spread:.2f} LU (max allowed {max_spread_lu:.2f} LU).")
    if max_err > max_spread_lu:
        errors.append(f"Max scene loudness error from {target_lufs:.1f} LUFS is {max_err:.2f} LU (max allowed {max_spread_lu:.2f} LU).")

    return {
        "passed": len(errors) == 0,
        "scene_count_checked": len(measured),
        "min_lufs": round(min(vals), 2),
        "max_lufs": round(max(vals), 2),
        "spread_lu": spread,
        "max_target_error_lu": max_err,
        "errors": errors,
        "warnings": warnings,
    }
