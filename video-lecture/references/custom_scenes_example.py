"""Template for pluggable custom animated scenes (--custom-scenes).

Any scene in lecture.json whose `visual_type` matches a `build_<visual_type>`
function in this file will be rendered by that function instead of the built-in
declarative layouts.

Signature:
    def build_<visual_type>(sm: dict, idx: int, total: int, engine) -> tuple[np.ndarray, list]:
        ...
        return base_rgb_uint8, layers_list
"""

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _make_live_mc_frames(engine, w_px: int = 1080, h_px: int = 620, n_steps: int = 32) -> list:
    """Example animated Matplotlib histogram accumulating 500 Monte Carlo runs."""
    rng = np.random.default_rng(2027)
    unbiased = rng.normal(-1.0, 0.08, 500)
    biased = rng.normal(0.30, 0.07, 500)
    counts = np.unique(np.linspace(5, 500, n_steps).astype(int))
    counts[-1] = 500

    pal = engine.theme_hex
    dpi = 150
    bins = np.linspace(-1.35, 0.65, 48)
    frames = []

    for k in counts:
        fig, ax = plt.subplots(figsize=(w_px / dpi, h_px / dpi), dpi=dpi)
        fig.patch.set_alpha(0.0)
        plt.subplots_adjust(left=0.09, right=0.97, top=0.78, bottom=0.15)
        ax.set_facecolor(pal["white"])
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(pal["rule_grey"])
        ax.spines["bottom"].set_color(pal["rule_grey"])
        ax.grid(axis="y", color=pal["rule_grey"], linewidth=0.5, alpha=0.8)

        ax.hist(unbiased[:k], bins=bins, color=pal["dark_grey"], alpha=0.82, label="Adjusted estimator")
        ax.hist(biased[:k], bins=bins, color=pal["primary"], alpha=0.82, label="Unadjusted estimator")
        ax.axvline(-1.0, color=pal["secondary"], linestyle="--", linewidth=2.0)

        ymax = max(14, int(k * 0.28)) if k < 300 else 150
        ax.set_xlim(-1.35, 0.65)
        ax.set_ylim(0, ymax)
        ax.set_xlabel("Estimated effect", fontsize=10, color=pal["mid_grey"])
        ax.set_ylabel("Simulated cohorts", fontsize=10, color=pal["mid_grey"])
        ax.set_title(f"Live Monte Carlo simulation: {k} / 500 cohorts", loc="left", fontsize=11.5, fontweight="bold", color=pal["dark_grey"], pad=26)
        ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=2, fontsize=9.5)
        frames.append(engine.fig_to_pil(fig))

    return frames


def build_custom_mc_demo(sm: dict, idx: int, total: int, engine):
    """Custom scene builder invoked when scene['visual_type'] == 'custom_mc_demo'."""
    base = engine.make_base_slide(sm["section_tag"], idx + 1, total, sm.get("act", 1), (idx + 1) / total)
    layers = engine.make_title_layers(sm["title"])

    # Left explanatory card
    im, dr = engine.new_layer_img()
    engine.draw_card(dr, 80, 214, 620, 420, fill=engine.LIGHT_GREY, accent_color=engine.PRIMARY, accent_w=8)
    engine.draw_pill(dr, 112, 238, "MONTE CARLO BENCHMARK", fill=engine.PRIMARY, font_size=15)
    engine.draw_wrapped(
        dr,
        "Across 500 repeated synthetic cohorts, random sampling error averages to zero around -1.00 while unadjusted confounding bias persists near +0.30.",
        112, 292, 556, engine.get_font("body", 21), engine.rgba(engine.DARK_GREY), line_spacing=1.35
    )
    layers.append(engine.Layer(im, start_t=engine.bt(sm, 0, 0.0), dur=0.45, anim="fade_slide", slide_dy=16))

    # Right live-animated Matplotlib sequence
    frames = _make_live_mc_frames(engine, w_px=1080, h_px=640, n_steps=32)
    layers.append(
        engine.FrameSequenceLayer(
            frames,
            x=750, y=214,
            start_t=engine.bt(sm, 0, 0.4),
            anim_end_t=max(engine.bt(sm, 0, 2.0), sm["duration_s"] - 1.5),
            fade_in=0.40,
        )
    )
    return base, layers
