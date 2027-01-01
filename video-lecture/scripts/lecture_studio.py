"""Multi-command CLI toolkit for producing animated 1080p instructional video lectures.

Subcommands:
  validate-spec   Validate JSON lecture specification, layouts, and font glyphs
  synthesize      Synthesize or ingest scene voiceover WAVs, align beats, write .srt & .md script
  preview         Render 1080p visual QA preview PNGs for each scene before encoding video
  render          Encode low-RAM per-scene H.264 segments, concat, and mux 48 kHz AAC + soft .srt
  verify          Inspect final MP4 streams/sync via ffprobe, check .srt, and extract sample frames
"""

import argparse
import base64
import gc
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path
from urllib import error as urllib_error
from urllib import request as urllib_request

import numpy as np
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from gfx_engine import (
    W, H, UNSAFE_GLYPH_SUBS,
    GraphicsEngine, FrameSequenceLayer, ease_in_out, load_custom_builders,
)

SAMPLE_RATE = 24000
GEMINI_TTS_MODELS = [
    "gemini-2.5-flash-preview-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
]

SCENE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def validate_scene_id(sid) -> str:
    """Ensure scene IDs are safe single-segment filename stems (no path traversal or quotes)."""
    if not isinstance(sid, str) or not SCENE_ID_RE.fullmatch(sid) or ".." in sid:
        raise ValueError(
            f"Invalid scene id {sid!r}: must match ^[A-Za-z0-9][A-Za-z0-9._-]*$ and must not contain '..'."
        )
    return sid


class RateLimitError(Exception):
    """Raised when a TTS API endpoint exceeds its rate or quota limit (HTTP 429)."""


class FileRateLimiter:
    """Cross-process rate limiter backed by time.monotonic() and a temp state file."""

    def __init__(self, name: str, requests_per_second: float = 0.5):
        self.delay = 1.0 / max(0.05, requests_per_second)
        self._last_mono = 0.0
        self._state_path = Path(tempfile.gettempdir()) / f"video_lecture_rl_{name}.stamp"

    def wait(self):
        now_mono = time.monotonic()
        elapsed = now_mono - self._last_mono
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        # Coordinate across concurrent processes via mtime spacing
        try:
            if self._state_path.exists():
                age = time.time() - self._state_path.stat().st_mtime
                if 0 <= age < self.delay:
                    time.sleep(self.delay - age)
            self._state_path.write_text(str(time.monotonic()), encoding="utf-8")
        except OSError:
            pass
        self._last_mono = time.monotonic()


def write_json_output(data: dict, output_path: str):
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Success! Output written to: {out}")


def require_ffmpeg():
    for binary in ("ffmpeg", "ffprobe"):
        if not shutil.which(binary):
            raise RuntimeError(
                f"Required binary '{binary}' was not found on PATH. "
                "Install FFmpeg (including ffprobe) before running video-lecture."
            )


def save_wav_mono(path: Path, pcm_int16: bytes, sr: int = SAMPLE_RATE):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_int16)


def normalize_any_audio_to_wav(src_bytes_or_path, dst_wav: Path, is_raw_l16_24k: bool = False):
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    if is_raw_l16_24k and isinstance(src_bytes_or_path, (bytes, bytearray)):
        save_wav_mono(dst_wav, bytes(src_bytes_or_path), SAMPLE_RATE)
        return
    if isinstance(src_bytes_or_path, (bytes, bytearray)):
        # Check if RIFF WAV @ 24kHz mono 16-bit directly
        if bytes(src_bytes_or_path[:4]) == b"RIFF":
            try:
                with wave.open(io.BytesIO(src_bytes_or_path), "rb") as wf:
                    if wf.getnchannels() == 1 and wf.getsampwidth() == 2 and wf.getframerate() == SAMPLE_RATE:
                        save_wav_mono(dst_wav, wf.readframes(wf.getnframes()), SAMPLE_RATE)
                        return
            except wave.Error:
                pass
        with tempfile.NamedTemporaryFile(suffix=".audio", delete=False) as tf:
            tf.write(src_bytes_or_path)
            tmp_in = Path(tf.name)
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_in), "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(dst_wav)],
                check=True,
            )
        finally:
            tmp_in.unlink(missing_ok=True)
    else:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src_bytes_or_path), "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", str(dst_wav)],
            check=True,
        )


def load_pcm_float(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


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


def find_pause_boundaries(arr: np.ndarray, beats: list, sr: int = SAMPLE_RATE) -> list:
    dur = len(arr) / sr
    n_beats = len(beats)
    if n_beats <= 1:
        return [(0.0, dur)]

    weights = []
    for b in beats:
        t = b["tts"]
        weights.append(len(t) + t.count(".") * 12 + t.count(";") * 10 + t.count(":") * 8 + t.count(",") * 4)
    total_w = max(1, sum(weights))

    hop = int(sr * 0.01)
    n_frames = len(arr) // hop
    energy = np.sqrt(np.mean(arr[: n_frames * hop].reshape(n_frames, hop) ** 2, axis=1))
    smooth = np.convolve(energy, np.ones(15) / 15.0, mode="same")

    cuts = [0.0]
    cum = 0.0
    for i in range(n_beats - 1):
        cum += weights[i]
        expected_t = dur * (cum / total_w)
        lo_t = max(cuts[-1] + 1.2, expected_t - 2.4)
        hi_t = min(dur - 1.2, expected_t + 2.4)
        lo_f, hi_f = max(0, int(lo_t / 0.01)), min(len(smooth) - 1, int(hi_t / 0.01))
        if hi_f > lo_f:
            seg = smooth[lo_f:hi_f]
            times = np.arange(lo_f, hi_f) * 0.01
            best_t = float(times[int(np.argmin(seg + 0.004 * np.abs(times - expected_t)))])
        else:
            best_t = expected_t
        cuts.append(best_t)
    cuts.append(dur)
    return [(round(cuts[i], 3), round(cuts[i + 1], 3)) for i in range(n_beats)]


# ==============================================================================
# Multi-Provider Rate-Limited TTS Clients
# ==============================================================================
class GeminiTTSProvider:
    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
    RPS = 0.5  # Safe spacing for Free/Tier-1 TTS limits

    def __init__(self, api_key: str, voice: str = "Aoede", style_prompt: str = ""):
        self.api_key = api_key
        self.voice = voice or "Aoede"
        self.style_prompt = style_prompt or ""
        self.limiter = FileRateLimiter("gemini_tts", self.RPS)
        self.model_idx = 0

    def _call_model(self, model: str, text: str, retries: int = 3) -> tuple:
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

    def synthesize_to_wav(self, text: str, dst_wav: Path):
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

    def synthesize_to_wav(self, text: str, dst_wav: Path):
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

    def synthesize_to_wav(self, text: str, dst_wav: Path):
        self.limiter.wait()
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
            tmp_mp3 = Path(tf.name)
        try:
            res = subprocess.run(
                [self.bin, "--voice", self.voice, "--text", text, "--write-media", str(tmp_mp3)],
                capture_output=True, text=True, timeout=60,
            )
            if res.returncode != 0:
                raise RuntimeError(f"edge-tts failed (exit {res.returncode}): {res.stderr.strip()[:500]}")
            normalize_any_audio_to_wav(tmp_mp3, dst_wav)
            return f"edge-tts:{self.voice}"
        finally:
            tmp_mp3.unlink(missing_ok=True)


def resolve_tts_provider(provider_arg: str, voice: str, style_prompt: str, wav_dir: str = None):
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
# Subcommand Implementations
# ==============================================================================
def cmd_validate_spec(args):
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    engine = GraphicsEngine(spec.get("meta", {}))
    builtins = set(engine.get_builtin_builders().keys())
    customs = set(load_custom_builders(args.custom_scenes).keys()) if args.custom_scenes else set()
    known = builtins | customs

    errors, warnings = [], []
    scenes = spec.get("scenes", [])
    if not scenes:
        errors.append("Specification contains zero scenes.")

    raw_str = json.dumps(spec, ensure_ascii=False)
    for bad_ch, repl in UNSAFE_GLYPH_SUBS.items():
        if bad_ch in raw_str:
            warnings.append(f"Auto-sanitizable glyph U+{ord(bad_ch):04X} ('{bad_ch}') detected; engine will map it to '{repl}'.")

    seen_ids = set()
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
        beats = sc.get("beats", [])
        if not beats:
            errors.append(f"Scene {sid}: beats[] must contain at least one beat.")
        for b_i, b in enumerate(beats):
            if not str(b.get("tts", "")).strip() or not str(b.get("sub", "")).strip():
                errors.append(f"Scene {sid} beat {b_i}: both 'tts' and 'sub' must be non-empty.")

    report = {
        "valid": len(errors) == 0,
        "scene_count": len(scenes),
        "total_beats": sum(len(s.get("beats", [])) for s in scenes),
        "resolved_fonts": engine._font_paths,
        "errors": errors,
        "warnings": warnings,
    }
    write_json_output(report, args.output)
    if errors:
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        sys.exit(1)


def _fmt_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h = ms // 3600000; ms %= 3600000
    m = ms // 60000;   ms %= 60000
    s = ms // 1000;    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _fmt_mmss(sec: float) -> str:
    m = int(sec) // 60
    s = int(round(sec)) % 60
    if s == 60:
        m += 1; s = 0
    return f"{m:02d}:{s:02d}"


def _wrap_sub(text: str, max_chars: int = 58) -> str:
    words = text.split()
    lines, cur, cur_len = [], [], 0
    for w in words:
        add = len(w) + (1 if cur else 0)
        if cur_len + add > max_chars and cur:
            lines.append(" ".join(cur)); cur, cur_len = [w], len(w)
        else:
            cur.append(w); cur_len += add
    if cur:
        lines.append(" ".join(cur))
    if len(lines) <= 2:
        return "\n".join(lines)
    mid = len(words) // 2
    return " ".join(words[:mid]) + "\n" + " ".join(words[mid:])


def cmd_synthesize(args):
    require_ffmpeg()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    meta = spec.get("meta", {})
    scenes = spec.get("scenes", [])
    for sc in scenes:
        validate_scene_id(sc.get("id"))
    work_dir = Path(args.work_dir)
    audio_dir = work_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    voice = args.voice or meta.get("voice", "")
    style_prompt = meta.get("style_prompt", "")

    # Only resolve live TTS provider if at least one scene lacks a cached WAV
    uncached = [s["id"] for s in scenes if not (audio_dir / f"{s['id']}.wav").exists()]
    prov_name, prov_obj = ("cached", None)
    if uncached:
        prov_name, prov_obj = resolve_tts_provider(args.provider, voice, style_prompt, args.wav_dir)

    lead_in, tail_pad = 0.55, 0.85
    tempo = float(args.tempo)
    timeline, master_pcm, srt_entries = [], [], []
    global_t, srt_idx = 0.0, 1
    used_models = []

    for idx, sc in enumerate(scenes):
        sid = sc["id"]
        raw_wav = audio_dir / f"{sid}.wav"
        if not raw_wav.exists() or raw_wav.stat().st_size < 2000:
            if prov_name == "wav-dir":
                src = prov_obj / f"{sid}.wav"
                if not src.exists():
                    raise RuntimeError(f"Missing pre-recorded WAV: {src}")
                normalize_any_audio_to_wav(src, raw_wav)
                used_models.append("wav-dir")
            else:
                full_tts = " ".join(b["tts"].strip() for b in sc["beats"])
                print(f"[{idx+1:02d}/{len(scenes)}] Synthesizing {sid} via {prov_name}...", file=sys.stderr)
                used = prov_obj.synthesize_to_wav(full_tts, raw_wav)
                used_models.append(used)

        arr = trim_silence(load_pcm_float(raw_wav))
        if abs(tempo - 1.0) > 0.01:
            tempo_tag = int(round(tempo * 100))
            tempo_wav = audio_dir / f"{sid}_t{tempo_tag}.wav"
            if not tempo_wav.exists():
                tmp_trim = audio_dir / f"{sid}_trim.wav"
                save_wav_mono(tmp_trim, (np.clip(arr, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes())
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp_trim), "-filter:a", f"atempo={tempo}", "-ar", str(SAMPLE_RATE), "-ac", "1", str(tempo_wav)],
                    check=True,
                )
                tmp_trim.unlink(missing_ok=True)
            arr = trim_silence(load_pcm_float(tempo_wav))

        rms = float(np.sqrt(np.mean(arr ** 2))) + 1e-8
        gain = min(0.14 / rms, 0.88 / (float(np.max(np.abs(arr))) + 1e-8))
        arr = np.clip(arr * gain, -0.95, 0.95)
        fade = int(SAMPLE_RATE * 0.015)
        if len(arr) > fade * 2:
            arr[:fade] *= np.linspace(0.0, 1.0, fade)
            arr[-fade:] *= np.linspace(1.0, 0.0, fade)

        speech_dur = len(arr) / SAMPLE_RATE
        spans = find_pause_boundaries(arr, sc["beats"])
        scene_audio = np.concatenate([
            np.zeros(int(round(lead_in * SAMPLE_RATE)), dtype=np.float32),
            arr,
            np.zeros(int(round(tail_pad * SAMPLE_RATE)), dtype=np.float32),
        ])
        scene_dur = len(scene_audio) / SAMPLE_RATE
        master_pcm.append((scene_audio * 32767.0).astype(np.int16))

        beats_info = []
        for b_i, (b, (bs, be)) in enumerate(zip(sc["beats"], spans)):
            ls, le = round(lead_in + bs, 3), round(lead_in + be, 3)
            as_t, ae_t = round(global_t + ls, 3), round(global_t + le, 3)
            beats_info.append({"index": b_i, "local_start": ls, "local_end": le, "abs_start": as_t, "abs_end": ae_t, "sub": b["sub"]})
            sub_txt = b["sub"].strip()
            if len(sub_txt) > 115 and (ae_t - as_t) > 4.5:
                mid = len(sub_txt) // 2
                split_at = -1
                for sep in (". ", "; ", ": ", ", ", " "):
                    pos = sub_txt.find(sep, max(0, mid - 25), min(len(sub_txt), mid + 25))
                    if pos != -1:
                        split_at = pos + len(sep); break
                if split_at == -1:
                    split_at = max(1, sub_txt.find(" ", mid))
                p1, p2 = sub_txt[:split_at].strip(), sub_txt[split_at:].strip()
                t_mid = as_t + (ae_t - as_t) * (len(p1) / max(1, len(p1) + len(p2)))
                srt_entries.append((srt_idx, as_t, t_mid - 0.05, _wrap_sub(p1))); srt_idx += 1
                srt_entries.append((srt_idx, t_mid, ae_t - 0.05, _wrap_sub(p2))); srt_idx += 1
            else:
                srt_entries.append((srt_idx, as_t, ae_t - 0.05, _wrap_sub(sub_txt))); srt_idx += 1

        timeline.append({
            "id": sid,
            "act": sc.get("act", 1),
            "section_tag": sc.get("section_tag", ""),
            "title": sc["title"],
            "visual_type": sc["visual_type"],
            "layout": sc.get("layout", {}),
            "start_s": round(global_t, 3),
            "duration_s": round(scene_dur, 3),
            "end_s": round(global_t + scene_dur, 3),
            "speech_dur_s": round(speech_dur, 3),
            "beats": beats_info,
        })
        global_t += scene_dur

    master_wav = work_dir / "master_narration.wav"
    save_wav_mono(master_wav, np.concatenate(master_pcm).tobytes(), SAMPLE_RATE)

    srt_path = Path(args.srt_out)
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    with open(srt_path, "w", encoding="utf-8") as sf:
        for idx_s, s_t, e_t, txt in srt_entries:
            sf.write(f"{idx_s}\n{_fmt_srt_time(s_t)} --> {_fmt_srt_time(e_t)}\n{txt}\n\n")

    script_md = Path(args.script_out)
    script_md.parent.mkdir(parents=True, exist_ok=True)
    md_lines = [
        f"# Lecture Script: {meta.get('title') or scenes[0]['title']}",
        "",
        f"**Course:** {meta.get('course', '')}  ",
        f"**Total duration:** {_fmt_mmss(global_t)} ({global_t:.1f} s)  ",
        "",
        "## Scene index",
        "",
        "| Scene | Start | End | Duration | Section | Title |",
        "| :--- | :---: | :---: | :---: | :--- | :--- |",
    ]
    for sc_t in timeline:
        md_lines.append(f"| {sc_t['id']} | {_fmt_mmss(sc_t['start_s'])} | {_fmt_mmss(sc_t['end_s'])} | {sc_t['duration_s']:.1f} s | {sc_t['section_tag']} | {sc_t['title']} |")
    md_lines.extend(["", "## Full narration by scene", ""])
    for sc_t, sc_s in zip(timeline, scenes):
        md_lines.append(f"### {sc_t['id']} ({_fmt_mmss(sc_t['start_s'])}–{_fmt_mmss(sc_t['end_s'])}): {sc_t['title']}")
        md_lines.append("")
        for bt_i, bs_i in zip(sc_t["beats"], sc_s["beats"]):
            md_lines.append(f"- **[{_fmt_mmss(bt_i['abs_start'])}]** {bs_i['tts']}")
        md_lines.append("")
    script_md.write_text("\n".join(md_lines), encoding="utf-8")

    out_data = {
        "provider": prov_name,
        "models_used": sorted(set(used_models)),
        "tempo": tempo,
        "total_duration_s": round(global_t, 3),
        "sample_rate": SAMPLE_RATE,
        "master_wav": str(master_wav.resolve()),
        "srt_path": str(srt_path.resolve()),
        "script_md_path": str(script_md.resolve()),
        "cue_count": len(srt_entries),
        "scenes": timeline,
    }
    write_json_output(out_data, args.output)


def _dispatch_scene(sm: dict, idx: int, total: int, engine: GraphicsEngine, custom_builders: dict):
    vtype = sm["visual_type"]
    if vtype in custom_builders:
        return custom_builders[vtype](sm, idx, total, engine)
    builtins = engine.get_builtin_builders()
    if vtype in builtins:
        return builtins[vtype](sm, idx, total)
    raise ValueError(f"Unknown visual_type '{vtype}' on scene {sm['id']}.")


def _render_frame(base: np.ndarray, layers: list, t: float) -> np.ndarray:
    canvas = base.copy()
    for lyr in layers:
        lyr.composite_into(canvas, t)
    return canvas


def _scene_state_key(layers: list, t: float):
    key = []
    for lyr in layers:
        if isinstance(lyr, FrameSequenceLayer):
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


def cmd_preview(args):
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    timings = json.loads(Path(args.timings).read_text(encoding="utf-8"))
    engine = GraphicsEngine(spec.get("meta", {}))
    custom_builders = load_custom_builders(args.custom_scenes)
    spec_by_id = {s["id"]: s for s in spec.get("scenes", [])}

    preview_dir = Path(args.preview_dir)
    preview_dir.mkdir(parents=True, exist_ok=True)
    filter_ids = {s.strip() for s in args.scenes.split(",") if s.strip()} if args.scenes else None

    scenes = timings["scenes"]
    rendered = []
    for idx, sm in enumerate(scenes):
        if filter_ids and sm["id"] not in filter_ids:
            continue
        merged = dict(sm)
        if sm["id"] in spec_by_id:
            merged["layout"] = spec_by_id[sm["id"]].get("layout", {})
            merged["visual_type"] = spec_by_id[sm["id"]]["visual_type"]
            merged["title"] = spec_by_id[sm["id"]]["title"]
            merged["section_tag"] = spec_by_id[sm["id"]].get("section_tag", "")
        base, layers = _dispatch_scene(merged, idx, len(scenes), engine, custom_builders)
        frame = _render_frame(base, layers, merged["duration_s"] * 0.94)
        sid = validate_scene_id(merged.get("id"))
        out_png = preview_dir / f"{sid}_preview.png"
        Image.fromarray(frame).save(str(out_png))
        rendered.append({"scene_id": sid, "preview_png": str(out_png.resolve())})
        del base, layers
        gc.collect()

    write_json_output({"rendered_count": len(rendered), "previews": rendered}, args.output)


def cmd_render(args):
    require_ffmpeg()
    t0 = time.monotonic()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    timings = json.loads(Path(args.timings).read_text(encoding="utf-8"))
    meta = spec.get("meta", {})
    engine = GraphicsEngine(meta)
    custom_builders = load_custom_builders(args.custom_scenes)
    spec_by_id = {s["id"]: s for s in spec.get("scenes", [])}

    fps = int(args.fps)
    crf = int(args.crf)
    threads = int(args.threads)
    xfade_frames = int(round(0.35 * fps))

    work_dir = Path(args.work_dir)
    seg_dir = work_dir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_log = work_dir / "ffmpeg_render.log"

    scenes = timings["scenes"]
    prev_tail = None
    total_frames = 0
    seg_files = []

    for idx, sm in enumerate(scenes):
        merged = dict(sm)
        if sm["id"] in spec_by_id:
            merged["layout"] = spec_by_id[sm["id"]].get("layout", {})
            merged["visual_type"] = spec_by_id[sm["id"]]["visual_type"]
            merged["title"] = spec_by_id[sm["id"]]["title"]
            merged["section_tag"] = spec_by_id[sm["id"]].get("section_tag", "")

        sid = validate_scene_id(merged.get("id"))
        n_frames = max(1, int(round(merged["duration_s"] * fps)))
        seg_path = seg_dir / f"{sid}.mp4"
        seg_files.append(seg_path)
        print(f"[{idx+1:02d}/{len(scenes)}] Encoding {sid} ({n_frames} frames)...", file=sys.stderr)

        base, layers = _dispatch_scene(merged, idx, len(scenes), engine, custom_builders)
        seg_cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
            "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage",
            "-crf", str(crf), "-threads", str(threads), "-rc-lookahead", "12",
            "-pix_fmt", "yuv420p", str(seg_path),
        ]
        with open(ffmpeg_log, "ab") as flog:
            proc = subprocess.Popen(seg_cmd, stdin=subprocess.PIPE, stderr=flog)
            c_key, c_frame, c_bytes = None, None, None
            for fi in range(n_frames):
                lt = fi / fps
                in_xfade = prev_tail is not None and fi < xfade_frames
                skey = None if in_xfade else _scene_state_key(layers, lt)
                if skey is not None and skey == c_key and c_bytes is not None:
                    f_bytes, frame = c_bytes, c_frame
                else:
                    frame = _render_frame(base, layers, lt)
                    if in_xfade:
                        alpha = int(round(ease_in_out(fi / xfade_frames) * 256))
                        frame = ((frame.astype(np.uint16) * alpha + prev_tail.astype(np.uint16) * (256 - alpha)) >> 8).astype(np.uint8)
                    f_bytes = frame.tobytes()
                    if skey is not None:
                        c_key, c_frame, c_bytes = skey, frame, f_bytes
                proc.stdin.write(f_bytes)
                total_frames += 1
                if fi == n_frames - 1:
                    prev_tail = frame.copy()
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError(f"FFmpeg segment encode failed on {sid}. Check {ffmpeg_log}")

        del base, layers, c_frame, c_bytes
        gc.collect()

    concat_txt = seg_dir / "concat.txt"
    def _escape_concat_path(p: Path) -> str:
        return str(p.resolve()).replace("'", "'\\''")

    concat_txt.write_text("".join(f"file '{_escape_concat_path(p)}'\n" for p in seg_files), encoding="utf-8")

    mp4_out = Path(args.mp4_out)
    mp4_out.parent.mkdir(parents=True, exist_ok=True)
    sub_lang = meta.get("subtitles_lang_code", "eng")
    mux_cmd = [
        "ffmpeg", "-y", "-loglevel", "warning",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", str(timings["master_wav"]),
        "-i", str(Path(args.srt).resolve()),
        "-map", "0:v:0", "-map", "1:a:0", "-map", "2:s:0",
        "-c:v", "copy",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:s", "mov_text",
        "-metadata:s:s:0", f"language={sub_lang}",
        "-metadata", f"title={meta.get('title') or scenes[0]['title']}",
        "-movflags", "+faststart", "-shortest",
        str(mp4_out),
    ]
    res = subprocess.run(mux_cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg final mux failed: {res.stderr[-1500:]}")

    write_json_output({
        "mp4_out": str(mp4_out.resolve()),
        "size_bytes": mp4_out.stat().st_size,
        "frames_written": total_frames,
        "duration_s": round(total_frames / fps, 3),
        "elapsed_s": round(time.monotonic() - t0, 2),
    }, args.output)


def cmd_verify(args):
    require_ffmpeg()
    mp4 = Path(args.mp4)
    srt = Path(args.srt)
    if not mp4.exists() or mp4.stat().st_size == 0:
        raise RuntimeError(f"MP4 file missing or empty: {mp4}")
    if not srt.exists() or srt.stat().st_size == 0:
        raise RuntimeError(f"SRT file missing or empty: {srt}")

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(mp4)],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(probe.stdout)
    streams = {s.get("codec_type"): s for s in info.get("streams", [])}
    checks = []
    if "video" not in streams:
        checks.append("Missing video stream")
    if "audio" not in streams:
        checks.append("Missing audio stream")
    if "subtitle" not in streams:
        checks.append("Missing embedded mov_text subtitle stream")

    v_dur = float(streams.get("video", {}).get("duration") or info["format"].get("duration", 0.0))
    a_dur = float(streams.get("audio", {}).get("duration") or v_dur)
    av_delta = abs(v_dur - a_dur)
    if av_delta > 0.35:
        checks.append(f"Audio/video duration drift too high: {av_delta:.3f}s")

    srt_text = srt.read_text(encoding="utf-8")
    cue_count = len(re.findall(r"^\d+$", srt_text, re.M))
    if cue_count == 0:
        checks.append("SRT contains zero cues")

    sample_dir = Path(args.sample_dir)
    sample_dir.mkdir(parents=True, exist_ok=True)
    n_samples = max(1, int(args.sample_count))
    extracted = []
    for i in range(n_samples):
        ts = max(0.2, v_dur * ((i + 0.5) / n_samples))
        out_png = sample_dir / f"verify_{i+1:02d}_{int(ts)}s.png"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{ts:.2f}", "-i", str(mp4), "-frames:v", "1", str(out_png)],
            check=True,
        )
        if not out_png.exists() or out_png.stat().st_size == 0:
            checks.append(f"Failed to decode verification frame at {ts:.2f}s")
        else:
            extracted.append(str(out_png.resolve()))

    report = {
        "passed": len(checks) == 0,
        "mp4_path": str(mp4.resolve()),
        "size_bytes": mp4.stat().st_size,
        "video_codec": streams.get("video", {}).get("codec_name"),
        "width": streams.get("video", {}).get("width"),
        "height": streams.get("video", {}).get("height"),
        "audio_codec": streams.get("audio", {}).get("codec_name"),
        "audio_sample_rate": streams.get("audio", {}).get("sample_rate"),
        "video_duration_s": round(v_dur, 3),
        "audio_duration_s": round(a_dur, 3),
        "av_delta_s": round(av_delta, 4),
        "srt_cues": cue_count,
        "sample_frames": extracted,
        "failures": checks,
    }
    write_json_output(report, args.output)
    if checks:
        print(f"Verification failed: {checks}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Video Lecture Studio CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate-spec", help="Validate lecture JSON spec and font glyphs")
    p_val.add_argument("--spec", required=True)
    p_val.add_argument("--custom-scenes", default=None)
    p_val.add_argument("--output", required=True)

    p_syn = sub.add_parser("synthesize", help="Synthesize scene audio, snap beat timings, and write .srt/.md")
    p_syn.add_argument("--spec", required=True)
    p_syn.add_argument("--work-dir", required=True)
    p_syn.add_argument("--srt-out", required=True)
    p_syn.add_argument("--script-out", required=True)
    p_syn.add_argument("--provider", choices=["auto", "gemini", "openai", "edge-tts", "wav-dir"], default="auto")
    p_syn.add_argument("--wav-dir", default=None)
    p_syn.add_argument("--voice", default="")
    p_syn.add_argument("--tempo", type=float, default=1.15)
    p_syn.add_argument("--output", required=True)

    p_pre = sub.add_parser("preview", help="Render 1080p QA preview PNGs per scene")
    p_pre.add_argument("--spec", required=True)
    p_pre.add_argument("--timings", required=True)
    p_pre.add_argument("--preview-dir", required=True)
    p_pre.add_argument("--scenes", default="")
    p_pre.add_argument("--custom-scenes", default=None)
    p_pre.add_argument("--output", required=True)

    p_ren = sub.add_parser("render", help="Render low-RAM 1080p H.264 MP4 with 48 kHz AAC and soft subtitles")
    p_ren.add_argument("--spec", required=True)
    p_ren.add_argument("--timings", required=True)
    p_ren.add_argument("--work-dir", required=True)
    p_ren.add_argument("--srt", required=True)
    p_ren.add_argument("--mp4-out", required=True)
    p_ren.add_argument("--custom-scenes", default=None)
    p_ren.add_argument("--fps", type=int, default=30)
    p_ren.add_argument("--crf", type=int, default=18)
    p_ren.add_argument("--threads", type=int, default=2)
    p_ren.add_argument("--output", required=True)

    p_ver = sub.add_parser("verify", help="Verify final MP4 streams, sync, subtitles, and decoded sample frames")
    p_ver.add_argument("--mp4", required=True)
    p_ver.add_argument("--srt", required=True)
    p_ver.add_argument("--sample-dir", required=True)
    p_ver.add_argument("--sample-count", type=int, required=True)
    p_ver.add_argument("--output", required=True)

    args = parser.parse_args()
    try:
        if args.command == "validate-spec":
            cmd_validate_spec(args)
        elif args.command == "synthesize":
            cmd_synthesize(args)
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
