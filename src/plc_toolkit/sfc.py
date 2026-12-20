"""Reusable Sequential Function Chart (SFC) high-DPI diagram renderer (Pillow).

Supports Windows CJK fonts out-of-the-box with automatic fallback on Linux/macOS CI runners.
"""
from functools import lru_cache
import pathlib
from PIL import Image, ImageDraw, ImageFont

NAVY = "#123450"
TEAL = "#006F70"
BLUE = "#225882"
GRAY = "#456078"
DARK = "#142C3D"
RUST = "#9F4227"

FONT_CANDIDATES_REG = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
FONT_CANDIDATES_BOLD = [
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


@lru_cache(None)
def _load_font(size: int, bold: bool = False):
    for fp in (FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REG):
        if pathlib.Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def render_sfc(
    title: str,
    subtitle: str,
    stages: list[tuple[str, str, str]],
    out_path: str | pathlib.Path,
    loops: list[tuple[int, int, int, str, str, str]] = (),
    notes: list[tuple[str, str]] = (),
) -> pathlib.Path:
    """Render an IEC 61131-3 style SFC diagram to PNG.

    stages: [(step_title, action_desc, next_transition_cond), ...] (S0 .. Sn)
    loops:  [(src_idx, dst_idx, x_lane, color_hex, cond_line1, cond_line2), ...]
    notes:  [(note_title, note_body), ...]
    """
    n_stages = len(stages)
    scale = 2
    base_h = 190 + 138 * n_stages + (50 + 58 * len(notes) if notes else 30)
    im = Image.new("RGB", (1600 * scale, base_h * scale), "white")
    d = ImageDraw.Draw(im)

    def label(x, y, s, z=30, c=NAVY, b=False, anchor="lm", maxw=None):
        while maxw and z > 18 and d.textlength(s, font=_load_font(z * scale, b)) > maxw * scale:
            z -= 1
        d.text((x * scale, y * scale), s, font=_load_font(z * scale, b), fill=c, anchor=anchor)

    def rect(a, b, x, y, fill=None, stroke=None, lw=3):
        d.rectangle(tuple(v * scale for v in (a, b, x, y)), fill, stroke, width=lw * scale)

    def line(*pts, c=NAVY, lw=4):
        d.line([(x * scale, y * scale) for x, y in pts], c, lw * scale)

    def tip(x, y, side="down", c=NAVY):
        ux, uy = {"down": (0, 1), "up": (0, -1), "right": (1, 0), "left": (-1, 0)}[side]
        d.polygon(
            [
                (x * scale, y * scale),
                ((x - 18 * ux + 10 * uy) * scale, (y - 18 * uy - 10 * ux) * scale),
                ((x - 18 * ux - 10 * uy) * scale, (y - 18 * uy + 10 * ux) * scale),
            ],
            fill=c,
        )

    def bar(x, y, c=NAVY):
        line((x - 25, y), (x + 25, y), c=c, lw=7)

    label(16, 36, title, 42, NAVY, True)
    if subtitle:
        label(1584, 38, subtitle, 28, GRAY, False, "rm")
    line((12, 74), (1588, 74), c=TEAL, lw=5)

    cx = 480
    y_of = lambda idx: 145 + 138 * idx
    for i, (st_name, action, trans) in enumerate(stages):
        y = y_of(i)
        if i < n_stages - 1:
            ty = y + 72
            line((cx, y + 38), (cx, y + 100))
            bar(cx, ty, NAVY)
            tip(cx, y + 100)
            label(528, ty, trans, 29, GRAY, maxw=1030)
        line((cx + 65, y), (620, y))
        rect(cx - 65, y - 38, cx + 65, y + 38, "white", NAVY, 4)
        if i == 0:
            rect(cx - 56, y - 29, cx + 56, y + 29, None, NAVY, 3)
        label(cx, y, f"S{i}", 34, NAVY, True, "mm")
        rect(620, y - 38, 1555, y + 38, "#F4F8FB", "#A8BDC9", 2)
        rect(620, y - 38, 905, y + 38, NAVY if i in (0, n_stages - 1) else TEAL)
        label(762, y, st_name, 30, "white", True, "mm", maxw=265)
        label(935, y, action, 29, DARK, maxw=600)

    for src, dst, x_lane, col, cond1, cond2 in loops:
        p, q = y_of(src) + 48, y_of(dst) - 48
        line((cx, p), (x_lane, p), (x_lane, q), (cx, q), c=col)
        tip(x_lane, (p + q) // 2, "up", col)
        tip(cx - 4, q, "right", col)
        bar(x_lane, p - 56, col)
        label(x_lane + 32, p - 84, cond1, 26, col, True, maxw=cx - x_lane - 95)
        if cond2:
            label(x_lane + 32, p - 42, cond2, 26, col, True, maxw=cx - x_lane - 95)

    last_y = y_of(n_stages - 1)
    line((cx, last_y + 38), (cx, last_y + 92), (28, last_y + 92), (28, 96), (cx, 96), (cx, y_of(0) - 38), c=NAVY)
    bar(cx, last_y + 66, NAVY)
    tip(28, (last_y + 96) // 2, "up", NAVY)
    tip(cx, y_of(0) - 38, "down", NAVY)
    label(528, last_y + 66, stages[-1][2], 29, GRAY, maxw=1030)

    if notes:
        ny0 = last_y + 132
        line((12, ny0), (1588, ny0), c=TEAL, lw=4)
        for idx, (nt, nb) in enumerate(notes):
            yy = ny0 + 38 + 56 * idx
            label(16, yy, nt, 29, RUST if idx == len(notes) - 1 else TEAL, True)
            label(245, yy, nb, 28, DARK, maxw=1330)

    out_p = pathlib.Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_p, dpi=(300, 300))
    return out_p
