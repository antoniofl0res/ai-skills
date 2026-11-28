"""Portable low-RAM 1080p motion-graphics engine and declarative slide builders.

Provides:
- Cross-platform font resolution (Windows, macOS, Linux, Matplotlib fallback)
- Five neutral built-in color themes + custom hex palette support
- Compact uint8 Layer and FrameSequenceLayer compositors (< 250 MB peak RAM)
- Eight declarative visual layouts:
    cover, two_column, card_grid, table_callouts,
    process_flow, dag, code_walkthrough, takeaways
- Pluggable custom Python/Matplotlib scene loader (--custom-scenes)
"""

import importlib.util
import math
import os
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080

THEMES = {
    "editorial-crimson": {
        "primary": "#C8102E",
        "secondary": "#4A0A18",
        "header": "#C45C6E",
        "muted": "#E8929A",
        "pale": "#F8C8CE",
        "tint": "#FDF0F1",
    },
    "academic-slate": {
        "primary": "#1F4E79",
        "secondary": "#102A43",
        "header": "#33658A",
        "muted": "#7CA5B8",
        "pale": "#D9E8F5",
        "tint": "#F0F6FA",
    },
    "ocean-teal": {
        "primary": "#0F766E",
        "secondary": "#11423F",
        "header": "#1D8A82",
        "muted": "#67B7B0",
        "pale": "#CCFBF1",
        "tint": "#F0FDFA",
    },
    "forest-sage": {
        "primary": "#2D6A4F",
        "secondary": "#1B4332",
        "header": "#407963",
        "muted": "#74C69D",
        "pale": "#D8F3DC",
        "tint": "#F2FBF5",
    },
    "monochrome-ink": {
        "primary": "#2B2B2B",
        "secondary": "#1F1F1F",
        "header": "#3D3D3D",
        "muted": "#7A7A7A",
        "pale": "#E0E0E0",
        "tint": "#F5F5F5",
    },
}

NEUTRALS = {
    "dark_grey": "#2B2B2B",
    "mid_grey": "#5A5A5A",
    "caption_grey": "#999999",
    "rule_grey": "#D0D0D0",
    "light_grey": "#F2F2F2",
    "code_bg": "#F7F7F7",
    "white": "#FFFFFF",
}

FONT_CANDIDATES = {
    "heading": [
        "bahnschrift.ttf", "SegoeUIBold.ttf", "segoeuib.ttf",
        "HelveticaNeue.ttc", "SFNSDisplay.ttf", "Arial Bold.ttf", "arialbd.ttf",
        "Inter-Bold.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf",
    ],
    "body": [
        "segoeui.ttf", "HelveticaNeue.ttc", "SFNSText.ttf", "Arial.ttf", "arial.ttf",
        "Inter-Regular.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf",
    ],
    "body_bold": [
        "segoeuib.ttf", "Arial Bold.ttf", "arialbd.ttf", "HelveticaNeue.ttc",
        "Inter-Bold.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf",
    ],
    "code": [
        "consola.ttf", "Menlo.ttc", "SFMono-Regular.otf", "Courier New.ttf",
        "JetBrainsMono-Regular.ttf", "LiberationMono-Regular.ttf", "DejaVuSansMono.ttf",
    ],
    "code_bold": [
        "consolab.ttf", "Menlo.ttc", "Courier New Bold.ttf",
        "JetBrainsMono-Bold.ttf", "LiberationMono-Bold.ttf", "DejaVuSansMono-Bold.ttf",
    ],
}

UNSAFE_GLYPH_SUBS = {
    "\u2212": "-",     # Unicode minus often missing in variable display fonts
    "\u22a5": "_|_",   # Perpendicular symbol often missing in UI sans fonts
}


def hex_to_rgb(h: str) -> tuple:
    s = h.strip().lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def rgba(color: tuple, alpha: int = 255) -> tuple:
    return (color[0], color[1], color[2], alpha)


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 3 * x * x - 2 * x * x * x


def _system_font_dirs() -> list:
    dirs = []
    if sys.platform == "win32":
        windir = os.environ.get("WINDIR", r"C:\Windows")
        dirs.append(Path(windir) / "Fonts")
        local_app = os.environ.get("LOCALAPPDATA")
        if local_app:
            dirs.append(Path(local_app) / "Microsoft" / "Windows" / "Fonts")
    elif sys.platform == "darwin":
        dirs.extend([
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
            Path.home() / "Library" / "Fonts",
        ])
    else:
        dirs.extend([
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            Path.home() / ".local" / "share" / "fonts",
            Path.home() / ".fonts",
        ])
    return [d for d in dirs if d.exists()]


def resolve_font_path(role: str) -> str:
    candidates = FONT_CANDIDATES.get(role, FONT_CANDIDATES["body"])
    fdirs = _system_font_dirs()
    for cand in candidates:
        cand_lower = cand.lower()
        for d in fdirs:
            direct = d / cand
            if direct.exists():
                return str(direct)
            for p in d.rglob("*"):
                if p.is_file() and p.name.lower() == cand_lower:
                    return str(p)
    # Universal cross-platform fallback via matplotlib's bundled TrueType fonts
    try:
        from matplotlib import font_manager
        prop = font_manager.FontProperties(
            family="monospace" if "code" in role else "sans-serif",
            weight="bold" if ("bold" in role or role == "heading") else "normal",
        )
        return font_manager.findfont(prop)
    except Exception:
        return ""


def sanitize_text(text: str) -> str:
    if not text:
        return ""
    out = str(text)
    for bad, rep in UNSAFE_GLYPH_SUBS.items():
        if bad in out:
            out = out.replace(bad, rep)
    return out


class Layer:
    """Compact uint8 RGBA layer that animates onto a 1920x1080 RGB uint8 canvas."""

    def __init__(
        self,
        img: Image.Image,
        x: int = 0,
        y: int = 0,
        start_t: float = 0.0,
        dur: float = 0.45,
        anim: str = "fade_slide",
        slide_dy: int = 20,
        slide_dx: int = 0,
        end_t: float = None,
        end_dur: float = 0.25,
    ):
        arr = np.array(img.convert("RGBA"), dtype=np.uint8)
        ys, xs = np.where(arr[:, :, 3] > 0)
        if len(xs) == 0:
            self.empty = True
            return
        self.empty = False
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        cropped = arr[y0:y1, x0:x1]
        self.rgb = np.ascontiguousarray(cropped[:, :, :3], dtype=np.uint8)
        self.a = np.ascontiguousarray(cropped[:, :, 3:4], dtype=np.uint8)
        self.x = x + x0
        self.y = y + y0
        self.w = x1 - x0
        self.h = y1 - y0
        self.start_t = start_t
        self.dur = max(0.001, dur)
        self.anim = anim
        self.slide_dy = slide_dy
        self.slide_dx = slide_dx
        self.end_t = end_t
        self.end_dur = max(0.001, end_dur)

    def composite_into(self, canvas: np.ndarray, t: float):
        if self.empty or t < self.start_t:
            return
        if self.end_t is not None and t >= self.end_t + self.end_dur:
            return

        p = 1.0 if self.anim == "instant" else ease_out_cubic((t - self.start_t) / self.dur)
        fade_out = 1.0
        if self.end_t is not None and t > self.end_t:
            fade_out = 1.0 - ease_out_cubic((t - self.end_t) / self.end_dur)

        dx, dy = 0, 0
        alpha_mult = fade_out
        crop_x0, crop_x1 = 0, self.w
        crop_y0, crop_y1 = 0, self.h

        if self.anim == "fade_slide":
            alpha_mult *= p
            dy = int(round(self.slide_dy * (1.0 - p)))
            dx = int(round(self.slide_dx * (1.0 - p)))
        elif self.anim == "fade":
            alpha_mult *= p
        elif self.anim == "wipe_right":
            crop_x1 = max(1, int(round(self.w * p)))
        elif self.anim == "wipe_left":
            crop_x0 = min(self.w - 1, int(round(self.w * (1.0 - p))))
        elif self.anim == "wipe_down":
            crop_y1 = max(1, int(round(self.h * p)))

        if alpha_mult <= 0.005:
            return

        dst_x0 = self.x + dx + crop_x0
        dst_y0 = self.y + dy + crop_y0
        dst_x1 = self.x + dx + crop_x1
        dst_y1 = self.y + dy + crop_y1

        src_x0, src_y0 = crop_x0, crop_y0
        if dst_x0 < 0:
            src_x0 -= dst_x0; dst_x0 = 0
        if dst_y0 < 0:
            src_y0 -= dst_y0; dst_y0 = 0
        if dst_x1 > W:
            dst_x1 = W
        if dst_y1 > H:
            dst_y1 = H
        if dst_x1 <= dst_x0 or dst_y1 <= dst_y0:
            return

        src_x1 = src_x0 + (dst_x1 - dst_x0)
        src_y1 = src_y0 + (dst_y1 - dst_y0)

        a_u16 = self.a[src_y0:src_y1, src_x0:src_x1].astype(np.uint16)
        if alpha_mult < 0.998:
            a_u16 = (a_u16 * int(round(alpha_mult * 256))) >> 8
        fg = self.rgb[src_y0:src_y1, src_x0:src_x1].astype(np.uint16)
        bg = canvas[dst_y0:dst_y1, dst_x0:dst_x1].astype(np.uint16)
        canvas[dst_y0:dst_y1, dst_x0:dst_x1] = ((fg * a_u16 + bg * (255 - a_u16) + 127) // 255).astype(np.uint8)


class FrameSequenceLayer:
    """Animated sequence of RGBA PIL images stored compactly as uint8."""

    def __init__(self, frames_rgba: list, x: int, y: int, start_t: float, anim_end_t: float, fade_in: float = 0.35):
        self.frames = []
        for im in frames_rgba:
            arr = np.array(im.convert("RGBA"), dtype=np.uint8)
            self.frames.append((
                np.ascontiguousarray(arr[:, :, :3], dtype=np.uint8),
                np.ascontiguousarray(arr[:, :, 3:4], dtype=np.uint8),
            ))
        self.x = x
        self.y = y
        self.h, self.w = self.frames[0][0].shape[:2]
        self.start_t = start_t
        self.anim_end_t = max(start_t + 0.1, anim_end_t)
        self.fade_in = fade_in

    def composite_into(self, canvas: np.ndarray, t: float):
        if t < self.start_t:
            return
        prog = max(0.0, min(1.0, (t - self.start_t) / (self.anim_end_t - self.start_t)))
        idx = min(len(self.frames) - 1, int(round(prog * (len(self.frames) - 1))))
        alpha_mult = ease_out_cubic((t - self.start_t) / self.fade_in) if t < self.start_t + self.fade_in else 1.0
        fg_u8, a_u8 = self.frames[idx]
        y1 = min(H, self.y + self.h)
        x1 = min(W, self.x + self.w)
        sh, sw = y1 - self.y, x1 - self.x
        a_u16 = a_u8[:sh, :sw].astype(np.uint16)
        if alpha_mult < 0.998:
            a_u16 = (a_u16 * int(round(alpha_mult * 256))) >> 8
        fg = fg_u8[:sh, :sw].astype(np.uint16)
        bg = canvas[self.y:y1, self.x:x1].astype(np.uint16)
        canvas[self.y:y1, self.x:x1] = ((fg * a_u16 + bg * (255 - a_u16) + 127) // 255).astype(np.uint8)


class GraphicsEngine:
    """Theme-aware graphics context exposing drawing primitives and 8 built-in layouts."""

    Layer = Layer
    FrameSequenceLayer = FrameSequenceLayer
    rgba = staticmethod(rgba)

    def __init__(self, meta: dict):
        self.meta = meta or {}
        theme_cfg = self.meta.get("theme", "editorial-crimson")
        if isinstance(theme_cfg, dict):
            base_t = dict(THEMES["editorial-crimson"])
            base_t.update(theme_cfg)
        else:
            base_t = dict(THEMES.get(str(theme_cfg), THEMES["editorial-crimson"]))

        self.theme_hex = {**NEUTRALS, **base_t}
        self.PRIMARY = hex_to_rgb(self.theme_hex["primary"])
        self.SECONDARY = hex_to_rgb(self.theme_hex["secondary"])
        self.HEADER = hex_to_rgb(self.theme_hex["header"])
        self.MUTED = hex_to_rgb(self.theme_hex["muted"])
        self.PALE = hex_to_rgb(self.theme_hex["pale"])
        self.TINT = hex_to_rgb(self.theme_hex["tint"])

        self.DARK_GREY = hex_to_rgb(NEUTRALS["dark_grey"])
        self.MID_GREY = hex_to_rgb(NEUTRALS["mid_grey"])
        self.CAPTION_GREY = hex_to_rgb(NEUTRALS["caption_grey"])
        self.RULE_GREY = hex_to_rgb(NEUTRALS["rule_grey"])
        self.LIGHT_GREY = hex_to_rgb(NEUTRALS["light_grey"])
        self.CODE_BG = hex_to_rgb(NEUTRALS["code_bg"])
        self.WHITE = hex_to_rgb(NEUTRALS["white"])

        self._font_paths = {r: resolve_font_path(r) for r in FONT_CANDIDATES}
        self._font_cache = {}

    def color_by_name(self, name: str) -> tuple:
        mapping = {
            "primary": self.PRIMARY,
            "secondary": self.SECONDARY,
            "header": self.HEADER,
            "muted": self.MUTED,
            "pale": self.PALE,
            "tint": self.TINT,
            "dark": self.DARK_GREY,
            "mid": self.MID_GREY,
            "light": self.LIGHT_GREY,
            "white": self.WHITE,
        }
        if isinstance(name, str) and name.startswith("#"):
            return hex_to_rgb(name)
        return mapping.get(str(name).lower(), self.PRIMARY)

    def get_font(self, role: str, size: int) -> ImageFont.FreeTypeFont:
        key = (role, size)
        if key in self._font_cache:
            return self._font_cache[key]
        p = self._font_paths.get(role) or self._font_paths.get("body")
        if p and os.path.exists(p):
            fnt = ImageFont.truetype(p, size)
            if role == "heading" and "bahnschrift" in os.path.basename(p).lower():
                try:
                    fnt.set_variation_by_axes([600, 100])
                except Exception:
                    pass
        else:
            fnt = ImageFont.load_default()
        self._font_cache[key] = fnt
        return fnt

    @staticmethod
    def new_layer_img() -> tuple:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        return im, ImageDraw.Draw(im)

    @staticmethod
    def fig_to_pil(fig) -> Image.Image:
        import matplotlib.pyplot as plt
        fig.canvas.draw()
        buf = np.asarray(fig.canvas.buffer_rgba())
        im = Image.fromarray(buf.copy(), mode="RGBA")
        plt.close(fig)
        return im

    @staticmethod
    def bt(sm: dict, idx: int, offset: float = 0.0) -> float:
        beats = sm.get("beats", [])
        if not beats:
            return max(0.0, offset)
        i = max(0, min(int(idx), len(beats) - 1))
        return max(0.0, float(beats[i]["local_start"]) + offset)

    @staticmethod
    def bt_end(sm: dict, idx: int) -> float:
        beats = sm.get("beats", [])
        if not beats:
            return float(sm.get("duration_s", 5.0))
        i = max(0, min(int(idx), len(beats) - 1))
        return float(beats[i]["local_end"])

    def wrap_text(self, draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list:
        text = sanitize_text(text)
        words = text.split()
        lines, cur = [], []
        for w in words:
            test = " ".join(cur + [w])
            if draw.textlength(test, font=font) <= max_w or not cur:
                cur.append(w)
            else:
                lines.append(" ".join(cur))
                cur = [w]
        if cur:
            lines.append(" ".join(cur))
        return lines

    def draw_wrapped(self, draw, text: str, x: int, y: int, max_w: int, font, fill, line_spacing: float = 1.32, align: str = "left") -> int:
        cur_y = y
        for para in str(text).split("\n"):
            if not para.strip():
                cur_y += int(font.size * 0.6)
                continue
            lines = self.wrap_text(draw, para, font, max_w)
            bbox = font.getbbox("Ag")
            lh = int(round((bbox[3] - bbox[1]) * line_spacing))
            for ln in lines:
                if align == "center":
                    lw = draw.textlength(ln, font=font)
                    draw.text((x + (max_w - lw) / 2, cur_y), ln, font=font, fill=fill)
                elif align == "right":
                    lw = draw.textlength(ln, font=font)
                    draw.text((x + max_w - lw, cur_y), ln, font=font, fill=fill)
                else:
                    draw.text((x, cur_y), ln, font=font, fill=fill)
                cur_y += lh
        return cur_y

    def draw_bullet(self, draw, x: int, y: int, max_w: int, lead_bold: str, body_text: str, font_size: int = 21, dash_color=None, line_spacing: float = 1.30) -> int:
        lead_bold = sanitize_text(lead_bold)
        body_text = sanitize_text(body_text)
        f_reg = self.get_font("body", font_size)
        f_bld = self.get_font("body_bold", font_size)
        dc = dash_color or self.PRIMARY
        draw.text((x, y), "–", font=f_bld, fill=rgba(dc))
        indent = 26
        if lead_bold:
            full = (lead_bold + " " + body_text).strip()
            lines = self.wrap_text(draw, full, f_reg, max_w - indent)
            bbox = f_reg.getbbox("Ag")
            lh = int(round((bbox[3] - bbox[1]) * line_spacing))
            cur_y = y
            rem_bold = lead_bold
            for ln in lines:
                if rem_bold:
                    if ln.startswith(rem_bold):
                        draw.text((x + indent, cur_y), rem_bold, font=f_bld, fill=rgba(self.DARK_GREY))
                        bw = draw.textlength(rem_bold, font=f_bld)
                        draw.text((x + indent + bw, cur_y), ln[len(rem_bold):], font=f_reg, fill=rgba(self.MID_GREY))
                        rem_bold = ""
                    else:
                        draw.text((x + indent, cur_y), ln, font=f_bld, fill=rgba(self.DARK_GREY))
                        rem_bold = rem_bold[len(ln):].lstrip()
                else:
                    draw.text((x + indent, cur_y), ln, font=f_reg, fill=rgba(self.MID_GREY))
                cur_y += lh
            return cur_y
        return self.draw_wrapped(draw, body_text, x + indent, y, max_w - indent, f_reg, rgba(self.MID_GREY), line_spacing)

    def draw_pill(self, draw, x: int, y: int, text: str, fill=None, text_color=None, font_size: int = 15, pad_x: int = 16, pad_y: int = 7) -> tuple:
        text = sanitize_text(text)
        fill = fill or self.PRIMARY
        text_color = text_color or self.WHITE
        fnt = self.get_font("body_bold", font_size)
        tw = int(round(draw.textlength(text, font=fnt)))
        bbox = fnt.getbbox("AG")
        th = bbox[3] - bbox[1]
        w, h = tw + pad_x * 2, th + pad_y * 2 + 2
        draw.rounded_rectangle([x, y, x + w, y + h], radius=6, fill=rgba(fill))
        draw.text((x + pad_x, y + pad_y - 2), text, font=fnt, fill=rgba(text_color))
        return (w, h)

    def draw_card(self, draw, x: int, y: int, w: int, h: int, fill=None, accent_color=None, accent_w: int = 8, border_color=None, radius: int = 10):
        fill = fill or self.LIGHT_GREY
        draw.rounded_rectangle(
            [x, y, x + w, y + h],
            radius=radius,
            fill=rgba(fill),
            outline=rgba(border_color) if border_color else None,
            width=2 if border_color else 0,
        )
        if accent_color is not None and accent_w > 0:
            draw.rounded_rectangle([x, y, x + accent_w, y + h], radius=min(radius, 4), fill=rgba(accent_color))

    def draw_arrow(self, draw, x1: float, y1: float, x2: float, y2: float, color=None, width: int = 5, head_len: float = 18, head_w: float = 11, dashed: bool = False):
        color = color or self.DARK_GREY
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 1:
            return
        ux, uy = dx / dist, dy / dist
        px, py = -uy, ux
        shaft_end = max(0.0, dist - head_len * 0.78)
        if not dashed:
            draw.line([(x1, y1), (x1 + ux * shaft_end, y1 + uy * shaft_end)], fill=rgba(color), width=width)
        else:
            pos = 0.0
            while pos < shaft_end:
                seg_end = min(shaft_end, pos + 18.0)
                draw.line([(x1 + ux * pos, y1 + uy * pos), (x1 + ux * seg_end, y1 + uy * seg_end)], fill=rgba(color), width=width)
                pos += 30.0
        bx, by = x2 - ux * head_len, y2 - uy * head_len
        draw.polygon([(x2, y2), (bx + px * head_w, by + py * head_w), (bx - px * head_w, by - py * head_w)], fill=rgba(color))

    def make_base_slide(self, section_tag: str, slide_num: int, total_slides: int, act: int, progress_frac: float) -> np.ndarray:
        img = Image.new("RGB", (W, H), self.WHITE)
        d = ImageDraw.Draw(img)

        d.rectangle([0, 0, W, 86], fill=self.HEADER)
        inst = sanitize_text(self.meta.get("institution", "")).strip()
        course = sanitize_text(self.meta.get("course", "Instructional Lecture")).strip()
        hdr_left = f"{inst}   |   {course}" if inst else course
        d.text((80, 29), hdr_left, font=self.get_font("heading", 21), fill=self.WHITE)

        st = sanitize_text(section_tag)
        f_r = self.get_font("body", 18)
        rw = d.textlength(st, font=f_r)
        d.text((W - 80 - rw, 31), st, font=f_r, fill=self.PALE)

        d.rectangle([0, 86, W, 91], fill=self.LIGHT_GREY)
        pw = int(round(W * max(0.0, min(1.0, progress_frac))))
        if pw > 0:
            d.rectangle([0, 86, pw, 91], fill=self.PRIMARY)

        d.line([(80, 1020), (W - 80, 1020)], fill=self.RULE_GREY, width=1)
        f_ft = self.get_font("body", 17)
        parts = [p for p in [inst, self.meta.get("module", ""), self.meta.get("subtitle", ""), self.meta.get("year", "")] if p]
        ft_left = sanitize_text("  |  ".join(parts) if parts else course)
        d.text((80, 1034), ft_left, font=f_ft, fill=self.CAPTION_GREY)

        num_txt = f"{slide_num:02d} / {total_slides:02d}"
        nw = d.textlength(num_txt, font=f_ft)
        d.text((W - 80 - nw, 1034), num_txt, font=f_ft, fill=self.CAPTION_GREY)

        acts_count = int(self.meta.get("acts_count", 5))
        if acts_count > 0 and act > 0:
            dot_start_x = int(W - 80 - nw - (acts_count * 22 + 25))
            for i in range(1, acts_count + 1):
                cx, cy = dot_start_x + (i - 1) * 22, 1045
                r = 5 if i == act else 4
                col = self.PRIMARY if i == act else (self.HEADER if i < act else self.RULE_GREY)
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)

        return np.array(img, dtype=np.uint8)

    def make_title_layers(self, title_text: str, start_t: float = 0.05) -> list:
        img_t, d_t = self.new_layer_img()
        d_t.text((80, 114), sanitize_text(title_text), font=self.get_font("heading", 42), fill=rgba(self.DARK_GREY))
        img_b, d_b = self.new_layer_img()
        d_b.rectangle([80, 174, 168, 179], fill=rgba(self.PRIMARY))
        d_b.line([(168, 177), (W - 80, 177)], fill=rgba(self.RULE_GREY), width=1)
        return [
            Layer(img_t, start_t=start_t, dur=0.40, anim="fade_slide", slide_dy=12),
            Layer(img_b, start_t=start_t + 0.12, dur=0.45, anim="wipe_right"),
        ]

    # --------------------------------------------------------------------------
    # 8 Built-in Declarative Visual Layout Builders
    # --------------------------------------------------------------------------
    def build_cover(self, sm: dict, idx: int, total: int) -> tuple:
        lay = sm.get("layout", {})
        roadmap = lay.get("roadmap", [])
        rail_x = 1320 if roadmap else W

        img = Image.new("RGB", (W, H), self.WHITE)
        d = ImageDraw.Draw(img)
        if roadmap:
            d.rectangle([rail_x, 0, W, H], fill=self.SECONDARY)
        d.rectangle([0, 0, rail_x, 12], fill=self.HEADER)
        d.line([(88, 1005), (rail_x - 70, 1005)], fill=self.RULE_GREY, width=1)
        parts = [p for p in [self.meta.get("institution", ""), self.meta.get("subtitle", ""), self.meta.get("year", "")] if p]
        d.text((88, 1022), sanitize_text("  |  ".join(parts) if parts else self.meta.get("course", "")), font=self.get_font("body", 18), fill=self.CAPTION_GREY)
        base = np.array(img, dtype=np.uint8)

        layers = []
        max_left_w = rail_x - 180

        im, dr = self.new_layer_img()
        self.draw_pill(dr, 88, 140, lay.get("eyebrow", sm.get("section_tag", "VIDEO LECTURE")), fill=self.PRIMARY, font_size=17, pad_x=20, pad_y=9)
        dr.text((88, 204), sanitize_text(self.meta.get("course", "")).upper(), font=self.get_font("body_bold", 19), fill=rgba(self.HEADER))
        layers.append(Layer(im, start_t=0.10, dur=0.50, anim="fade_slide", slide_dy=16))

        im, dr = self.new_layer_img()
        end_y = self.draw_wrapped(dr, sm["title"], 88, 258, max_left_w, self.get_font("heading", 60), rgba(self.DARK_GREY), line_spacing=1.18)
        layers.append(Layer(im, start_t=0.35, dur=0.55, anim="fade_slide", slide_dy=22))

        rule_y = max(440, end_y + 22)
        im, dr = self.new_layer_img()
        dr.rectangle([88, rule_y, 260, rule_y + 7], fill=rgba(self.PRIMARY))
        layers.append(Layer(im, start_t=0.65, dur=0.50, anim="wipe_right"))

        if lay.get("lead"):
            im, dr = self.new_layer_img()
            self.draw_wrapped(dr, lay["lead"], 88, rule_y + 36, max_left_w, self.get_font("body", 25), rgba(self.MID_GREY), line_spacing=1.38)
            layers.append(Layer(im, start_t=self.bt(sm, min(1, len(sm["beats"]) - 1), -0.1), dur=0.55, anim="fade_slide", slide_dy=18))

        if lay.get("objective_text"):
            im, dr = self.new_layer_img()
            self.draw_card(dr, 88, 696, max_left_w, 165, fill=self.LIGHT_GREY, accent_color=self.HEADER, accent_w=8)
            dr.text((124, 720), sanitize_text(lay.get("objective_title", "LEARNING OBJECTIVES")), font=self.get_font("body_bold", 17), fill=rgba(self.PRIMARY))
            self.draw_wrapped(dr, lay["objective_text"], 124, 752, max_left_w - 60, self.get_font("body", 21), rgba(self.DARK_GREY), line_spacing=1.34)
            layers.append(Layer(im, start_t=self.bt(sm, min(1, len(sm["beats"]) - 1), 1.4), dur=0.55, anim="fade_slide", slide_dy=18))

        if roadmap:
            im, dr = self.new_layer_img()
            dr.text((rail_x + 56, 148), sanitize_text(lay.get("roadmap_title", "LECTURE ROADMAP")), font=self.get_font("body_bold", 18), fill=rgba(self.PALE))
            dr.line([(rail_x + 56, 184), (W - 56, 184)], fill=rgba(self.HEADER), width=1)
            layers.append(Layer(im, start_t=0.45, dur=0.45, anim="fade"))

            r_beat = int(lay.get("roadmap_beat", len(sm["beats"]) - 1))
            t_start = self.bt(sm, r_beat, 0.2)
            step_dt = max(0.55, (self.bt_end(sm, r_beat) - t_start - 1.0) / max(1, len(roadmap)))
            row_h = min(145, int(740 / max(1, len(roadmap))))
            for j, item in enumerate(roadmap):
                im, dr = self.new_layer_img()
                yy = 224 + j * row_h
                dr.text((rail_x + 56, yy), sanitize_text(item.get("num", f"{j+1:02d}")), font=self.get_font("heading", 30), fill=rgba(self.PALE))
                dr.text((rail_x + 114, yy + 2), sanitize_text(item.get("title", "")), font=self.get_font("body_bold", 22), fill=rgba(self.WHITE))
                if item.get("desc"):
                    self.draw_wrapped(dr, item["desc"], rail_x + 114, yy + 36, 420, self.get_font("body", 18), rgba(self.PALE), line_spacing=1.26)
                layers.append(Layer(im, start_t=t_start + j * step_dt, dur=0.45, anim="fade_slide", slide_dy=16))

        return base, layers

    def build_two_column(self, sm: dict, idx: int, total: int) -> tuple:
        base = self.make_base_slide(sm["section_tag"], idx + 1, total, sm.get("act", 1), (idx + 1) / total)
        layers = self.make_title_layers(sm["title"])
        lay = sm.get("layout", {})
        top_y = 210
        if lay.get("intro"):
            im, dr = self.new_layer_img()
            top_y = self.draw_wrapped(dr, lay["intro"], 80, 204, 1760, self.get_font("body", 21), rgba(self.MID_GREY)) + 16
            layers.append(Layer(im, start_t=self.bt(sm, 0, 0.0), dur=0.45, anim="fade_slide", slide_dy=12))

        im, dr = self.new_layer_img()
        dr.rounded_rectangle([80, top_y, 926, top_y + 54], radius=6, fill=rgba(self.PRIMARY))
        dr.text((108, top_y + 14), sanitize_text(lay.get("left_header", "LEFT TRACK")), font=self.get_font("body_bold", 19), fill=rgba(self.WHITE))
        dr.rounded_rectangle([994, top_y, 1840, top_y + 54], radius=6, fill=rgba(self.SECONDARY))
        dr.text((1022, top_y + 14), sanitize_text(lay.get("right_header", "RIGHT TRACK")), font=self.get_font("body_bold", 19), fill=rgba(self.PALE))
        dr.line([(960, top_y), (960, 980)], fill=rgba(self.RULE_GREY), width=2)
        layers.append(Layer(im, start_t=self.bt(sm, 0, 0.1), dur=0.45, anim="fade_slide", slide_dy=14))

        rows = lay.get("rows", [])
        avail_h = 980 - (top_y + 72)
        step_h = min(180, int(avail_h / max(1, len(rows))))
        card_h = step_h - 18
        for r_i, row in enumerate(rows):
            yy = top_y + 74 + r_i * step_h
            im, dr = self.new_layer_img()
            left = row.get("left", {})
            right = row.get("right", {})
            if left:
                self.draw_card(dr, 80, yy, 846, card_h, fill=self.LIGHT_GREY, accent_color=self.PRIMARY, accent_w=7)
                dr.text((112, yy + 16), sanitize_text(left.get("title", "")), font=self.get_font("heading", 23), fill=rgba(self.DARK_GREY))
                self.draw_wrapped(dr, left.get("text", ""), 112, yy + 52, 790, self.get_font("body", 19), rgba(self.MID_GREY), line_spacing=1.26)
            if right:
                self.draw_card(dr, 994, yy, 846, card_h, fill=self.TINT, accent_color=self.SECONDARY, accent_w=7)
                dr.text((1026, yy + 16), sanitize_text(right.get("title", "")), font=self.get_font("heading", 23), fill=rgba(self.DARK_GREY))
                self.draw_wrapped(dr, right.get("text", ""), 1026, yy + 52, 790, self.get_font("body", 19), rgba(self.MID_GREY), line_spacing=1.26)
            layers.append(Layer(im, start_t=self.bt(sm, row.get("beat", r_i), float(row.get("offset", 0.0))), dur=0.50, anim="fade_slide", slide_dy=18))

        return base, layers

    def build_card_grid(self, sm: dict, idx: int, total: int) -> tuple:
        base = self.make_base_slide(sm["section_tag"], idx + 1, total, sm.get("act", 1), (idx + 1) / total)
        layers = self.make_title_layers(sm["title"])
        lay = sm.get("layout", {})

        top_y = 212
        if lay.get("intro"):
            im, dr = self.new_layer_img()
            top_y = self.draw_wrapped(dr, lay["intro"], 80, 204, 1760, self.get_font("body", 21), rgba(self.MID_GREY)) + 16
            layers.append(Layer(im, start_t=self.bt(sm, 0, 0.0), dur=0.40, anim="fade_slide", slide_dy=12))

        banner = lay.get("banner")
        bot_limit = 825 if banner else 985
        cards = lay.get("cards", [])
        ncols = int(lay.get("columns", 2 if len(cards) != 3 else 3))
        nrows = max(1, math.ceil(len(cards) / ncols))
        gutter_x, gutter_y = 38, 26
        cw = int((1760 - gutter_x * (ncols - 1)) / ncols)
        ch = int((bot_limit - top_y - gutter_y * (nrows - 1)) / nrows)

        for i, c in enumerate(cards):
            ci, ri = i % ncols, i // ncols
            cx = 80 + ci * (cw + gutter_x)
            cy = top_y + ri * (ch + gutter_y)
            acc = self.color_by_name(c.get("accent", "primary"))
            im, dr = self.new_layer_img()
            self.draw_card(dr, cx, cy, cw, ch, fill=self.LIGHT_GREY, accent_color=acc, accent_w=8)
            cur_y = cy + 22
            if c.get("pill"):
                _, ph = self.draw_pill(dr, cx + 30, cur_y, c["pill"], fill=acc, font_size=14)
                cur_y += ph + 14
            if c.get("title"):
                cur_y = self.draw_wrapped(dr, c["title"], cx + 30, cur_y, cw - 54, self.get_font("heading", 24), rgba(self.DARK_GREY), line_spacing=1.2) + 10
            if c.get("text"):
                cur_y = self.draw_wrapped(dr, c["text"], cx + 30, cur_y, cw - 54, self.get_font("body", 19), rgba(self.MID_GREY), line_spacing=1.30) + 10
            for sec in c.get("sections", []):
                dr.text((cx + 30, cur_y), sanitize_text(sec.get("label", "")).upper(), font=self.get_font("body_bold", 14), fill=rgba(self.HEADER))
                dr.line([(cx + 30, cur_y + 20), (cx + cw - 26, cur_y + 20)], fill=rgba(self.RULE_GREY), width=1)
                cur_y = self.draw_wrapped(dr, sec.get("text", ""), cx + 30, cur_y + 28, cw - 54, self.get_font("body", 18), rgba(self.DARK_GREY), line_spacing=1.25) + 12
            for bul in c.get("bullets", []):
                cur_y = self.draw_bullet(dr, cx + 30, cur_y, cw - 54, bul.get("lead", ""), bul.get("text", ""), font_size=18) + 6
            layers.append(Layer(im, start_t=self.bt(sm, c.get("beat", i), float(c.get("offset", 0.0))), dur=0.50, anim="fade_slide", slide_dy=20))

        if banner:
            im, dr = self.new_layer_img()
            self.draw_card(dr, 80, 845, 1760, 140, fill=self.SECONDARY, accent_color=self.PRIMARY, accent_w=8)
            dr.text((116, 864), sanitize_text(banner.get("tag", "KEY TAKEAWAY")), font=self.get_font("body_bold", 15), fill=rgba(self.PALE))
            self.draw_wrapped(dr, banner.get("text", ""), 116, 894, 1690, self.get_font("body_bold", 20), rgba(self.WHITE), line_spacing=1.28)
            layers.append(Layer(im, start_t=self.bt(sm, banner.get("beat", len(sm["beats"]) - 1), float(banner.get("offset", 0.0))), dur=0.50, anim="fade_slide", slide_dy=16))

        return base, layers

    def build_table_callouts(self, sm: dict, idx: int, total: int) -> tuple:
        base = self.make_base_slide(sm["section_tag"], idx + 1, total, sm.get("act", 1), (idx + 1) / total)
        layers = self.make_title_layers(sm["title"])
        lay = sm.get("layout", {})

        rows = lay.get("rows", [])
        headers = lay.get("headers", [])
        n_cols = max(1, len(headers))
        weights = lay.get("col_widths") or ([1.0 / n_cols] * n_cols)
        tbl_h = 84 + len(rows) * 52

        im, dr = self.new_layer_img()
        self.draw_card(dr, 80, 208, 1760, tbl_h + 26, fill=self.WHITE, accent_color=self.HEADER, accent_w=8, border_color=self.RULE_GREY)
        dr.text((114, 224), sanitize_text(lay.get("table_title", "SUMMARY TABLE")), font=self.get_font("body_bold", 16), fill=rgba(self.DARK_GREY))
        dr.rectangle([114, 258, 1806, 300], fill=rgba(self.PRIMARY))
        inner_w = 1692
        col_xs = [114]
        for w in weights[:-1]:
            col_xs.append(col_xs[-1] + int(round(inner_w * w)))
        for cx, htxt in zip(col_xs, headers):
            dr.text((cx + 12, 269), sanitize_text(htxt), font=self.get_font("body_bold", 18), fill=rgba(self.WHITE))
        for r_i, r in enumerate(rows):
            ry = 302 + r_i * 52
            if r_i % 2 == 1:
                dr.rectangle([114, ry, 1806, ry + 52], fill=rgba(self.LIGHT_GREY))
            dr.line([(114, ry + 52), (1806, ry + 52)], fill=rgba(self.RULE_GREY), width=1)
            for c_i, (cx, cell) in enumerate(zip(col_xs, r)):
                fnt = self.get_font("body_bold", 18) if c_i == 0 else self.get_font("body", 18)
                dr.text((cx + 12, ry + 14), sanitize_text(cell), font=fnt, fill=rgba(self.DARK_GREY if c_i == 0 else self.MID_GREY))
        layers.append(Layer(im, start_t=self.bt(sm, 0, 0.0), dur=0.50, anim="fade_slide", slide_dy=16))

        callouts = lay.get("callouts", [])
        if callouts:
            cy = 208 + tbl_h + 52
            ch = max(160, 980 - cy)
            cw = int((1760 - 38 * (len(callouts) - 1)) / len(callouts))
            for i, cal in enumerate(callouts):
                cx = 80 + i * (cw + 38)
                im, dr = self.new_layer_img()
                self.draw_card(dr, cx, cy, cw, ch, fill=self.LIGHT_GREY if i % 2 == 0 else self.TINT, accent_color=self.DARK_GREY if i % 2 == 0 else self.PRIMARY, accent_w=8)
                cur_y = cy + 22
                if cal.get("pill"):
                    _, ph = self.draw_pill(dr, cx + 30, cur_y, cal["pill"], fill=self.DARK_GREY if i % 2 == 0 else self.PRIMARY, font_size=14)
                    cur_y += ph + 14
                if cal.get("title"):
                    cur_y = self.draw_wrapped(dr, cal["title"], cx + 30, cur_y, cw - 56, self.get_font("heading", 24), rgba(self.DARK_GREY)) + 10
                if cal.get("text"):
                    cur_y = self.draw_wrapped(dr, cal["text"], cx + 30, cur_y, cw - 56, self.get_font("body", 19), rgba(self.DARK_GREY)) + 10
                for b in cal.get("bullets", []):
                    cur_y = self.draw_bullet(dr, cx + 30, cur_y, cw - 56, b.get("lead", ""), b.get("text", ""), font_size=19) + 10
                layers.append(Layer(im, start_t=self.bt(sm, cal.get("beat", min(i + 1, len(sm["beats"]) - 1)), float(cal.get("offset", 0.0))), dur=0.50, anim="fade_slide", slide_dy=18))

        return base, layers

    def build_process_flow(self, sm: dict, idx: int, total: int) -> tuple:
        base = self.make_base_slide(sm["section_tag"], idx + 1, total, sm.get("act", 1), (idx + 1) / total)
        layers = self.make_title_layers(sm["title"])
        lay = sm.get("layout", {})
        steps = lay.get("steps", [])
        side = lay.get("side_card")
        step_w = 1020 if side else 1760
        step_gap = 26
        sh = int((768 - step_gap * max(0, len(steps) - 1)) / max(1, len(steps)))

        for i, st in enumerate(steps):
            sy = 214 + i * (sh + step_gap)
            col = self.SECONDARY if i == len(steps) - 1 else self.PRIMARY
            im, dr = self.new_layer_img()
            self.draw_card(dr, 80, sy, step_w, sh, fill=self.TINT if i == len(steps) - 1 else self.LIGHT_GREY, accent_color=col, accent_w=8)
            dr.rounded_rectangle([110, sy + 20, 156, sy + 66], radius=8, fill=rgba(col))
            num = sanitize_text(st.get("num", str(i + 1)))
            nw = dr.textlength(num, font=self.get_font("heading", 26))
            dr.text((133 - nw / 2, sy + 28), num, font=self.get_font("heading", 26), fill=rgba(self.WHITE))
            dr.text((174, sy + 24), sanitize_text(st.get("title", "")), font=self.get_font("body_bold", 19), fill=rgba(self.DARK_GREY))
            self.draw_wrapped(dr, st.get("text", ""), 174, sy + 58, step_w - 120, self.get_font("body", 19), rgba(self.MID_GREY), line_spacing=1.28)
            if i < len(steps) - 1:
                self.draw_arrow(dr, 133, sy + sh + 3, 133, sy + sh + step_gap - 3, color=self.PRIMARY, width=4, head_len=10, head_w=7)
            layers.append(Layer(im, start_t=self.bt(sm, st.get("beat", i), float(st.get("offset", 0.0))), dur=0.48, anim="fade_slide", slide_dy=16))

        if side:
            im, dr = self.new_layer_img()
            self.draw_card(dr, 1140, 214, 700, 768, fill=self.WHITE, accent_color=self.PRIMARY, accent_w=8, border_color=self.RULE_GREY)
            cur_y = 242
            if side.get("pill"):
                _, ph = self.draw_pill(dr, 1176, cur_y, side["pill"], fill=self.PRIMARY, font_size=15)
                cur_y += ph + 20
            if side.get("title"):
                cur_y = self.draw_wrapped(dr, side["title"], 1176, cur_y, 628, self.get_font("heading", 28), rgba(self.DARK_GREY)) + 16
            if side.get("text"):
                cur_y = self.draw_wrapped(dr, side["text"], 1176, cur_y, 628, self.get_font("body", 21), rgba(self.MID_GREY), line_spacing=1.35) + 18
            for b in side.get("bullets", []):
                cur_y = self.draw_bullet(dr, 1176, cur_y, 628, b.get("lead", ""), b.get("text", ""), font_size=20) + 12
            layers.append(Layer(im, start_t=self.bt(sm, side.get("beat", len(sm["beats"]) - 1), float(side.get("offset", 0.0))), dur=0.50, anim="fade_slide", slide_dy=18))

        return base, layers

    def build_dag(self, sm: dict, idx: int, total: int) -> tuple:
        base = self.make_base_slide(sm["section_tag"], idx + 1, total, sm.get("act", 1), (idx + 1) / total)
        layers = self.make_title_layers(sm["title"])
        lay = sm.get("layout", {})
        banner = lay.get("banner")
        box_x, box_y, box_w, box_h = 80, 210, 1760, (610 if banner else 760)

        node_map = {}
        nw_def, nh_def = 340, 118
        for nd in lay.get("nodes", []):
            cx = int(round(box_x + nw_def / 2 + float(nd["x"]) * (box_w - nw_def)))
            cy = int(round(box_y + nh_def / 2 + float(nd["y"]) * (box_h - nh_def)))
            x0, y0, x1, y1 = int(cx - nw_def / 2), int(cy - nh_def / 2), int(cx + nw_def / 2), int(cy + nh_def / 2)
            node_map[nd["id"]] = (cx, cy, x0, y0, x1, y1)

            style = nd.get("style", "neutral")
            fill = self.TINT if style == "tint" else (self.DARK_GREY if style == "dark" else self.LIGHT_GREY)
            border = self.PRIMARY if (style == "tint" or nd.get("conditioned")) else self.DARK_GREY
            tcol = self.WHITE if style == "dark" else self.DARK_GREY

            im, dr = self.new_layer_img()
            if nd.get("conditioned"):
                dr.rounded_rectangle([x0 - 8, y0 - 8, x1 + 8, y1 + 8], radius=16, fill=None, outline=rgba(self.PRIMARY), width=3)
            dr.rounded_rectangle([x0, y0, x1, y1], radius=12, fill=rgba(fill), outline=rgba(border), width=3)
            ttl = sanitize_text(nd.get("title", ""))
            f_t = self.get_font("heading", 26)
            tw = dr.textlength(ttl, font=f_t)
            if nd.get("subtitle"):
                sub = sanitize_text(nd["subtitle"])
                f_s = self.get_font("body", 18)
                sw = dr.textlength(sub, font=f_s)
                dr.text((cx - tw / 2, cy - 26), ttl, font=f_t, fill=rgba(tcol))
                dr.text((cx - sw / 2, cy + 10), sub, font=f_s, fill=rgba(self.PALE if style == "dark" else self.MID_GREY))
            else:
                dr.text((cx - tw / 2, cy - 14), ttl, font=f_t, fill=rgba(tcol))
            layers.append(Layer(im, start_t=self.bt(sm, nd.get("beat", 0), float(nd.get("offset", 0.0))), dur=0.48, anim="fade_slide", slide_dy=16))

        for ed in lay.get("edges", []):
            if ed["from"] not in node_map or ed["to"] not in node_map:
                continue
            cx1, cy1, _, _, _, _ = node_map[ed["from"]]
            cx2, cy2, _, _, _, _ = node_map[ed["to"]]
            dx, dy = cx2 - cx1, cy2 - cy1
            dist = math.hypot(dx, dy) + 1e-6
            ux, uy = dx / dist, dy / dist
            sx1, sy1 = cx1 + ux * 175, cy1 + uy * 62
            sx2, sy2 = cx2 - ux * 175, cy2 - uy * 62

            est = ed.get("style", "solid")
            dashed = "dashed" in est
            col = self.PRIMARY if "accent" in est else self.DARK_GREY
            im, dr = self.new_layer_img()
            self.draw_arrow(dr, sx1, sy1, sx2, sy2, color=col, width=6, dashed=dashed)
            if ed.get("label"):
                lbl = sanitize_text(ed["label"])
                f_l = self.get_font("body_bold", 20)
                lw = dr.textlength(lbl, font=f_l)
                mx, my = (sx1 + sx2) / 2, (sy1 + sy2) / 2 - 28
                dr.rounded_rectangle([mx - lw / 2 - 8, my - 4, mx + lw / 2 + 8, my + 28], radius=5, fill=rgba(self.WHITE))
                dr.text((mx - lw / 2, my), lbl, font=f_l, fill=rgba(col))
            layers.append(Layer(im, start_t=self.bt(sm, ed.get("beat", 0), float(ed.get("offset", 0.3))), dur=0.55, anim="wipe_right" if abs(dx) >= abs(dy) else "wipe_down"))

        if banner:
            im, dr = self.new_layer_img()
            self.draw_card(dr, 80, 840, 1760, 145, fill=self.TINT, accent_color=self.PRIMARY, accent_w=8, border_color=self.MUTED)
            cur_y = 858
            if banner.get("pill"):
                _, ph = self.draw_pill(dr, 114, cur_y, banner["pill"], fill=self.PRIMARY, font_size=14)
                cur_y += ph + 10
            self.draw_wrapped(dr, banner.get("text", ""), 114, cur_y, 1690, self.get_font("body", 20), rgba(self.DARK_GREY), line_spacing=1.28)
            layers.append(Layer(im, start_t=self.bt(sm, banner.get("beat", len(sm["beats"]) - 1), float(banner.get("offset", 0.0))), dur=0.50, anim="fade_slide", slide_dy=16))

        return base, layers

    def build_code_walkthrough(self, sm: dict, idx: int, total: int) -> tuple:
        base = self.make_base_slide(sm["section_tag"], idx + 1, total, sm.get("act", 1), (idx + 1) / total)
        layers = self.make_title_layers(sm["title"])
        lay = sm.get("layout", {})
        lines = lay.get("lines", [])
        code_x, code_y, code_w, code_h = 80, 212, 1050, 768
        line_top = code_y + 70
        line_h = min(38, max(26, int(670 / max(1, len(lines)))))
        font_sz = 19 if line_h >= 34 else 17

        im, dr = self.new_layer_img()
        self.draw_card(dr, code_x, code_y, code_w, code_h, fill=self.CODE_BG, accent_color=self.DARK_GREY, accent_w=7, border_color=self.RULE_GREY)
        self.draw_pill(dr, code_x + 28, code_y + 18, lay.get("code_pill", "CODE WALKTHROUGH"), fill=self.DARK_GREY, font_size=14)
        layers.append(Layer(im, start_t=0.05, dur=0.40, anim="fade"))

        hls = lay.get("highlights", [])
        for h_i, hl in enumerate(hls):
            t_on = self.bt(sm, hl.get("beat", h_i), float(hl.get("offset", 0.0)))
            t_off = self.bt(sm, hls[h_i + 1]["beat"], -0.1) if h_i + 1 < len(hls) else float(sm.get("duration_s", 10.0))
            im_h, dr_h = self.new_layer_img()
            hy0 = line_top + int(hl["start_line"]) * line_h - 4
            hy1 = line_top + int(hl["end_line"]) * line_h + 2
            dr_h.rectangle([code_x + 12, hy0, code_x + code_w - 12, hy1], fill=rgba(self.TINT))
            dr_h.rectangle([code_x + 12, hy0, code_x + 18, hy1], fill=rgba(self.PRIMARY))
            layers.append(Layer(im_h, start_t=t_on, dur=0.25, anim="fade", end_t=t_off, end_dur=0.20))

        im_c, dr_c = self.new_layer_img()
        f_c = self.get_font("code", font_sz)
        f_cb = self.get_font("code_bold", font_sz)
        for i, ln in enumerate(lines):
            ln_s = sanitize_text(ln)
            cy = line_top + i * line_h
            if ln_s.strip().startswith("#"):
                dr_c.text((code_x + 28, cy), ln_s, font=f_cb, fill=rgba(self.HEADER))
            else:
                dr_c.text((code_x + 28, cy), ln_s, font=f_c, fill=rgba(self.DARK_GREY))
        layers.append(Layer(im_c, start_t=0.15, dur=0.45, anim="fade"))

        rx, rw, ry = 1164, 676, 212
        console = lay.get("console")
        if console:
            ch = 84 + len(console.get("lines", [])) * 34
            im, dr = self.new_layer_img()
            self.draw_card(dr, rx, ry, rw, ch, fill=self.DARK_GREY, accent_color=self.PRIMARY, accent_w=8)
            dr.text((rx + 30, ry + 20), sanitize_text(console.get("title", "CONSOLE OUTPUT")), font=self.get_font("body_bold", 15), fill=rgba(self.PALE))
            for j, cln in enumerate(console.get("lines", [])):
                dr.text((rx + 30, ry + 56 + j * 32), sanitize_text(cln), font=self.get_font("code_bold", 20), fill=rgba(self.WHITE))
            layers.append(Layer(im, start_t=self.bt(sm, console.get("beat", len(sm["beats"]) - 1), float(console.get("offset", 0.0))), dur=0.45, anim="fade_slide", slide_dy=16))
            ry += ch + 24

        bars = lay.get("bars")
        if bars:
            items = bars.get("items", [])
            bh = 110 + len(items) * 64
            im, dr = self.new_layer_img()
            self.draw_card(dr, rx, ry, rw, bh, fill=self.WHITE, accent_color=self.PRIMARY, accent_w=8, border_color=self.RULE_GREY)
            dr.text((rx + 30, ry + 20), sanitize_text(bars.get("title", "COMPARISON")), font=self.get_font("body_bold", 16), fill=rgba(self.DARK_GREY))
            vmin, vmax = float(bars.get("min_val", -1.2)), float(bars.get("max_val", 0.6))
            span = max(0.01, vmax - vmin)
            ax_x0, ax_w = rx + 185, rw - 320
            vx = lambda v: int(round(ax_x0 + (v - vmin) / span * ax_w))
            x_zero = vx(0.0)
            dr.line([(x_zero, ry + 58), (x_zero, ry + bh - 34)], fill=rgba(self.RULE_GREY), width=2)
            if "truth_val" in bars:
                xt = vx(float(bars["truth_val"]))
                dr.line([(xt, ry + 58), (xt, ry + bh - 34)], fill=rgba(self.SECONDARY), width=2)
            for j, it in enumerate(items):
                iy = ry + 68 + j * 60
                val = float(it["val"])
                col = self.color_by_name(it.get("style", "primary"))
                dr.text((rx + 30, iy + 8), sanitize_text(it.get("label", "")), font=self.get_font("body_bold", 18), fill=rgba(self.DARK_GREY))
                if val >= 0:
                    x1 = max(x_zero + 4, vx(val))
                    dr.rounded_rectangle([x_zero, iy + 4, x1, iy + 40], radius=4, fill=rgba(col))
                    dr.text((x1 + 10, iy + 8), sanitize_text(it.get("note", f"{val:+.2f}")), font=self.get_font("body_bold", 17), fill=rgba(col))
                else:
                    x0 = min(x_zero - 4, vx(val))
                    dr.rounded_rectangle([x0, iy + 4, x_zero, iy + 40], radius=4, fill=rgba(col))
                    dr.text((x0 + 10, iy + 8), sanitize_text(it.get("note", f"{val:+.2f}")), font=self.get_font("body_bold", 17), fill=rgba(self.WHITE))
            layers.append(Layer(im, start_t=self.bt(sm, bars.get("beat", len(sm["beats"]) - 1), float(bars.get("offset", 0.6))), dur=0.55, anim="fade_slide", slide_dy=16))

        return base, layers

    def build_takeaways(self, sm: dict, idx: int, total: int) -> tuple:
        base = self.make_base_slide(sm["section_tag"], idx + 1, total, sm.get("act", 1), 1.0 if idx == total - 1 else (idx + 1) / total)
        layers = self.make_title_layers(sm["title"])
        lay = sm.get("layout", {})
        items = lay.get("items", [])
        side_cards = lay.get("side_cards", [])
        lw = 1126 if side_cards else 1760
        gap = 16
        ih = int((768 - gap * max(0, len(items) - 1)) / max(1, len(items)))

        for j, it in enumerate(items):
            ty = 212 + j * (ih + gap)
            im, dr = self.new_layer_img()
            self.draw_card(dr, 80, ty, lw, ih, fill=self.LIGHT_GREY if j % 2 == 0 else self.TINT, accent_color=self.PRIMARY if j % 2 == 0 else self.SECONDARY, accent_w=8)
            dr.text((110, ty + 20), sanitize_text(it.get("num", f"{j+1:02d}")), font=self.get_font("heading", 34), fill=rgba(self.PRIMARY))
            cy = self.draw_wrapped(dr, it.get("lead", ""), 174, ty + 16, lw - 204, self.get_font("body_bold", 20), rgba(self.DARK_GREY))
            self.draw_wrapped(dr, it.get("text", ""), 174, cy + 4, lw - 204, self.get_font("body", 19), rgba(self.MID_GREY), line_spacing=1.24)
            layers.append(Layer(im, start_t=self.bt(sm, it.get("beat", min(j, len(sm["beats"]) - 1)), float(it.get("offset", 0.0))), dur=0.45, anim="fade_slide", slide_dy=16))

        if side_cards:
            sh = int((768 - 24 * max(0, len(side_cards) - 1)) / len(side_cards))
            for k, sc in enumerate(side_cards):
                sy = 212 + k * (sh + 24)
                dark = sc.get("style") == "dark"
                im, dr = self.new_layer_img()
                self.draw_card(dr, 1242, sy, 598, sh, fill=self.SECONDARY if dark else self.WHITE, accent_color=self.PRIMARY if dark else self.HEADER, accent_w=8, border_color=None if dark else self.RULE_GREY)
                cur_y = sy + 24
                if sc.get("pill"):
                    _, ph = self.draw_pill(dr, 1276, cur_y, sc["pill"], fill=self.PRIMARY if dark else self.HEADER, font_size=14)
                    cur_y += ph + 16
                if sc.get("title"):
                    cur_y = self.draw_wrapped(dr, sc["title"], 1276, cur_y, 534, self.get_font("heading", 26), rgba(self.WHITE if dark else self.DARK_GREY)) + 10
                if sc.get("text"):
                    cur_y = self.draw_wrapped(dr, sc["text"], 1276, cur_y, 534, self.get_font("body", 19), rgba(self.PALE if dark else self.MID_GREY)) + 10
                for b in sc.get("bullets", []):
                    if dark:
                        txt = f"–  {b.get('lead', '')} {b.get('text', '')}".strip()
                        cur_y = self.draw_wrapped(dr, txt, 1276, cur_y, 534, self.get_font("body", 18), rgba(self.PALE), line_spacing=1.26) + 8
                    else:
                        cur_y = self.draw_bullet(dr, 1276, cur_y, 534, b.get("lead", ""), b.get("text", ""), font_size=18) + 8
                layers.append(Layer(im, start_t=self.bt(sm, sc.get("beat", len(sm["beats"]) - 1), float(sc.get("offset", 0.0))), dur=0.50, anim="fade_slide", slide_dy=18))

        return base, layers

    def get_builtin_builders(self) -> dict:
        return {
            "cover": self.build_cover,
            "two_column": self.build_two_column,
            "card_grid": self.build_card_grid,
            "table_callouts": self.build_table_callouts,
            "process_flow": self.build_process_flow,
            "dag": self.build_dag,
            "code_walkthrough": self.build_code_walkthrough,
            "takeaways": self.build_takeaways,
        }


def load_custom_builders(custom_py: str) -> dict:
    if not custom_py:
        return {}
    p = Path(custom_py).resolve()
    if not p.exists():
        raise FileNotFoundError(f"Custom scenes module not found: {p}")
    spec = importlib.util.spec_from_file_location("custom_lecture_scenes", str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    builders = {}
    for attr in dir(mod):
        if attr.startswith("build_"):
            builders[attr[len("build_"):]] = getattr(mod, attr)
    return builders
