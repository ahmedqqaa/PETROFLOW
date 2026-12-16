"""Light-Paper 3Blue1Brown visual system & cached Tectonic LaTeX renderer."""

from __future__ import annotations

import hashlib
import html
import re
import subprocess
import tempfile
from pathlib import Path

import pymupdf
from manim import (
    BOLD,
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Create,
    DashedLine,
    Dot,
    FadeIn,
    FadeOut,
    Group,
    ImageMobject,
    LaggedStart,
    Line,
    ManimColor,
    MarkupText,
    NumberPlane,
    Rectangle,
    RoundedRectangle,
    SVGMobject,
    Text,
    VGroup,
    Write,
)

# ---------------------------------------------------------------------------
# Strict 3-Accent Light-Paper 3Blue1Brown Color System ("don't make it dark")
# Neutrals (60% canvas / 30% structure) + 3 Semantic Accents (Cobalt, Amber, Crimson)
# ---------------------------------------------------------------------------
BG_PAPER = "#F8F6F0"        # Warm archival paper
BG_CARD = "#FFFFFF"         # Crisp elevated surface
BG_ALT = "#EFEAE0"          # Recessed chip / band
BG_SHADOW = "#E5DFD2"       # Subtle paper shadow
GRID_LINE = "#E7E1D3"       # Faint coordinate grid
BORDER_SUBTLE = "#D8D0C0"   # Hairline card border

INK_PRIMARY = "#182433"     # Deep slate navy (12:1+ contrast on paper)
INK_SECONDARY = "#4D5F73"   # Muted steel slate
INK_MUTED = "#6E7E8F"       # Accessible neutral slate for secondary chart tiers

COBALT = "#1D5B9E"          # Accent 1 (Primary): Crude / Pipelines / Baseline Structure
COBALT_MID = "#4A82BE"
COBALT_LIGHT = "#D8E7F7"

AMBER = "#C67600"           # Accent 2 (Highlight): Refined Fuel / Margins / Insight
AMBER_LIGHT = "#FBEBD2"

CRIMSON = "#B83227"         # Accent 3 (Alert): Concentration / Bottleneck / Shock Risk
CRIMSON_LIGHT = "#FADCD9"

FONT_SANS = "Noto Sans"
FONT_SERIF = "DejaVu Serif"
FONT_MONO = "DejaVu Sans Mono"

TECTONIC_BIN = "/home/emily/.local/bin/tectonic"
TEX_CACHE_DIR = Path(__file__).resolve().parent / "tex_cache"


def _ensure_cache() -> None:
    TEX_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def tex_math(
    latex_body: str,
    font_size: float = 36,
    color: str | None = None,
    display: bool = True,
) -> SVGMobject:
    """Render LaTeX via Tectonic + PyMuPDF into a proportional vector SVGMobject.

    Preserves relative glyph proportions across fractions, integrals, and sums
    by scaling according to the SVG's natural typographic height in points.
    Supports predefined xcolor names: ink, slate, cobalt, amber, crimson, paper.
    """
    _ensure_cache()
    wrapped = f"$\\displaystyle {latex_body}$" if display else f"${latex_body}$"
    default_hex = (color or INK_PRIMARY).lstrip("#")
    doc_src = rf"""\documentclass[border=2pt]{{standalone}}
\usepackage{{amsmath,amssymb,xcolor}}
\definecolor{{ink}}{{HTML}}{{182433}}
\definecolor{{slate}}{{HTML}}{{4D5F73}}
\definecolor{{cobalt}}{{HTML}}{{1D5B9E}}
\definecolor{{amber}}{{HTML}}{{C67600}}
\definecolor{{crimson}}{{HTML}}{{B83227}}
\definecolor{{paper}}{{HTML}}{{F8F6F0}}
\definecolor{{defaultc}}{{HTML}}{{{default_hex}}}
\begin{{document}}
{{\color{{defaultc}}{wrapped}}}
\end{{document}}
"""
    key = hashlib.sha256(doc_src.encode("utf-8")).hexdigest()[:20]
    svg_path = TEX_CACHE_DIR / f"{key}.svg"

    if not svg_path.exists():
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            tex_file = tmp_dir / "eq.tex"
            pdf_file = tmp_dir / "eq.pdf"
            tex_file.write_text(doc_src, encoding="utf-8")
            subprocess.run(
                [TECTONIC_BIN, str(tex_file)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            pdf_doc = pymupdf.open(pdf_file)
            svg_str = pdf_doc[0].get_svg_image(matrix=pymupdf.Identity, text_as_path=True)
            svg_path.write_text(svg_str, encoding="utf-8")

    svg_text = svg_path.read_text(encoding="utf-8")
    m_h = re.search(r'height="([0-9.]+)"', svg_text)
    pt_height = float(m_h.group(1)) if m_h else 14.0

    mob = SVGMobject(str(svg_path))
    # 10pt LaTeX baseline -> ~0.036 Manim units per pt at font_size=36
    target_h = pt_height * 0.033 * (font_size / 36.0)
    mob.set_height(target_h)
    return mob


def animate_math(eq: SVGMobject, lag_ratio: float = 0.04) -> LaggedStart:
    """Progressive 3b1b glyph reveal preserving 100% solid ink on SVGMobject."""
    return LaggedStart(*[FadeIn(sub, shift=UP * 0.05) for sub in eq.submobjects], lag_ratio=lag_ratio)


def make_paper_grid(opacity: float = 0.55) -> NumberPlane:
    """Subtle editorial engineering grid behind light-paper slides."""
    grid = NumberPlane(
        x_range=[-8, 8, 1],
        y_range=[-4.5, 4.5, 1],
        x_length=16,
        y_length=9,
        background_line_style={
            "stroke_color": GRID_LINE,
            "stroke_width": 1.0,
            "stroke_opacity": opacity,
        },
        axis_config={
            "stroke_color": BORDER_SUBTLE,
            "stroke_width": 1.2,
            "stroke_opacity": opacity * 0.9,
        },
    )
    return grid


def make_header(
    kicker: str,
    title_lead: str,
    title_accent: str = "",
    accent_color: str = AMBER,
    slide_tag: str = "U.S. PETROLEUM · EIA 2024–2025",
) -> VGroup:
    """Clean 3b1b light-mode header band at the top of the frame."""
    kicker_txt = Text(
        kicker.upper(),
        font=FONT_SANS,
        weight=BOLD,
        font_size=15,
        color=accent_color,
    )
    if title_accent:
        markup = (
            f"{html.escape(title_lead)} "
            f"<span foreground='{accent_color}'>{html.escape(title_accent)}</span>"
        )
        title_row = MarkupText(
            markup,
            font=FONT_SANS,
            weight=BOLD,
            font_size=32,
            color=INK_PRIMARY,
        )
    else:
        title_row = Text(
            title_lead,
            font=FONT_SANS,
            weight=BOLD,
            font_size=32,
            color=INK_PRIMARY,
        )
    if title_row.width > 9.10:
        title_row.scale_to_fit_width(9.10)

    left_stack = VGroup(kicker_txt, title_row).arrange(DOWN, aligned_edge=LEFT, buff=0.06)
    left_stack.to_edge(UP, buff=0.25).set_x(-6.45 + left_stack.width / 2.0)

    tag_pill_txt = Text(
        slide_tag,
        font=FONT_MONO,
        font_size=13,
        color=INK_SECONDARY,
    )
    tag_pill_bg = RoundedRectangle(
        width=tag_pill_txt.width + 0.36,
        height=0.38,
        corner_radius=0.19,
        fill_color=BG_ALT,
        fill_opacity=1.0,
        stroke_color=BORDER_SUBTLE,
        stroke_width=1.0,
    )
    tag_pill = VGroup(tag_pill_bg, tag_pill_txt)
    tag_pill_txt.move_to(tag_pill_bg.get_center())
    tag_pill.to_edge(UP, buff=0.34).set_x(6.45 - tag_pill.width / 2.0)

    rule_y = left_stack.get_bottom()[1] - 0.14
    rule = Line(
        [-6.45, rule_y, 0],
        [6.45, rule_y, 0],
        stroke_color=BORDER_SUBTLE,
        stroke_width=1.5,
    )
    accent_tick = Line(
        [-6.45, rule_y, 0],
        [-4.95, rule_y, 0],
        stroke_color=accent_color,
        stroke_width=3.2,
    )
    return VGroup(left_stack, tag_pill, rule, accent_tick)


def make_card(
    width: float,
    height: float,
    fill_color: str = BG_CARD,
    border_color: str = BORDER_SUBTLE,
    corner_radius: float = 0.14,
    stroke_width: float = 1.4,
    with_shadow: bool = True,
) -> VGroup:
    """Elevated light-paper card with optional soft offset shadow."""
    box = RoundedRectangle(
        width=width,
        height=height,
        corner_radius=corner_radius,
        fill_color=fill_color,
        fill_opacity=1.0,
        stroke_color=border_color,
        stroke_width=stroke_width,
    )
    if with_shadow:
        shadow = RoundedRectangle(
            width=width,
            height=height,
            corner_radius=corner_radius,
            fill_color=BG_SHADOW,
            fill_opacity=0.65,
            stroke_width=0,
        ).shift(DOWN * 0.05 + RIGHT * 0.05)
        return VGroup(shadow, box)
    return VGroup(box)


def make_kpi_card(
    label: str,
    value_text: str,
    sub_text: str,
    accent: str = COBALT,
    width: float = 2.95,
    height: float = 1.48,
) -> VGroup:
    """Crisp KPI tile with high-contrast legible hierarchy."""
    card = make_card(width=width, height=height, corner_radius=0.14)
    body = card[-1]
    top_bar = Line(
        body.get_corner(UP + LEFT) + RIGHT * 0.18 + DOWN * 0.02,
        body.get_corner(UP + RIGHT) + LEFT * 0.18 + DOWN * 0.02,
        stroke_color=accent,
        stroke_width=4.5,
    )
    lbl = Text(label.upper(), font=FONT_SANS, weight=BOLD, font_size=14, color=INK_SECONDARY)
    val = Text(value_text, font=FONT_SANS, weight=BOLD, font_size=34, color=accent)
    if val.width > width - 0.44:
        val.scale_to_fit_width(width - 0.44)
    sub = Text(sub_text, font=FONT_SANS, font_size=14, color=INK_SECONDARY)
    if sub.width > width - 0.42:
        sub.scale_to_fit_width(width - 0.42)
    content = VGroup(lbl, val, sub).arrange(DOWN, aligned_edge=LEFT, buff=0.09)
    content.move_to(body.get_center()).align_to(body, LEFT).shift(RIGHT * 0.22)
    return VGroup(card, top_bar, content)


def _split_line_near_mid(text: str) -> str:
    """Split a long single-line string into two balanced lines near the middle space."""
    words = text.split()
    if len(words) <= 3:
        return text
    best_idx = len(words) // 2
    best_diff = 10**9
    for i in range(1, len(words)):
        left_len = len(" ".join(words[:i]))
        right_len = len(" ".join(words[i:]))
        if abs(left_len - right_len) < best_diff:
            best_diff = abs(left_len - right_len)
            best_idx = i
    return " ".join(words[:best_idx]) + "\n" + " ".join(words[best_idx:])


def make_callout(
    lead: str,
    body_text: str,
    accent: str = AMBER,
    width: float = 12.9,
    height: float = 0.84,
) -> VGroup:
    """Bottom editorial insight callout bar that wraps instead of shrinking font size."""
    t_lead_single = Text(lead + " ", font=FONT_SANS, weight=BOLD, font_size=18, color=accent)
    t_body_single = Text(body_text, font=FONT_SANS, font_size=17, color=INK_PRIMARY)
    single_row = VGroup(t_lead_single, t_body_single).arrange(RIGHT, buff=0.08, aligned_edge=DOWN)

    if single_row.width <= width - 0.60:
        box_h = height
        txt = single_row
    else:
        # Wrap onto 2 crisp 17pt lines instead of scaling the text down
        wrapped = _split_line_near_mid(f"{lead}  {body_text}")
        box_h = max(height, 0.96)
        txt = Text(wrapped, font=FONT_SANS, font_size=17, color=INK_PRIMARY, line_spacing=1.24)
        if txt.width > width - 0.60:
            txt.scale_to_fit_width(width - 0.60)
        # Highlight the lead prefix on line 1 using MarkupText so accent stays bold & clear
        first_line, second_line = wrapped.split("\n", 1)
        if first_line.startswith(lead):
            rest_first = first_line[len(lead):]
            markup = (
                f"<span foreground='{accent}'><b>{html.escape(lead)}</b></span>"
                f"{html.escape(rest_first)}\n{html.escape(second_line)}"
            )
            txt = MarkupText(markup, font=FONT_SANS, font_size=17, color=INK_PRIMARY, line_spacing=1.24)
            if txt.width > width - 0.60:
                txt.scale_to_fit_width(width - 0.60)

    card = make_card(
        width=width,
        height=box_h,
        fill_color=BG_CARD,
        border_color=BORDER_SUBTLE,
        corner_radius=0.10,
        with_shadow=True,
    )
    rect = card[-1]
    bar = Line(
        rect.get_corner(UP + LEFT) + DOWN * 0.10 + RIGHT * 0.02,
        rect.get_corner(DOWN + LEFT) + UP * 0.10 + RIGHT * 0.02,
        stroke_color=accent,
        stroke_width=5.0,
    )
    txt.move_to(rect.get_center()).align_to(rect, LEFT).shift(RIGHT * 0.26)
    return VGroup(card, bar, txt)


def make_badge(text: str, bg: str, fg: str, font_size: int = 15) -> VGroup:
    t = Text(text, font=FONT_SANS, weight=BOLD, font_size=font_size, color=fg)
    bg_box = RoundedRectangle(
        width=t.width + 0.30,
        height=t.height + 0.18,
        corner_radius=(t.height + 0.18) / 2,
        fill_color=bg,
        fill_opacity=1.0,
        stroke_color=fg,
        stroke_width=1.1,
    )
    t.move_to(bg_box.get_center())
    return VGroup(bg_box, t)


def make_logo_badge(
    image_path: str | Path,
    badge_height: float = 0.80,
    img_height: float = 0.54,
    pad_x: float = 0.18,
    min_width: float | None = None,
) -> Group:
    """Wrap a logo image in a clean elevated white container preserving strict aspect ratio."""
    img = ImageMobject(str(image_path))
    img.set(height=img_height)
    box_w = max(img.width + 2.0 * pad_x, min_width or 0.0)
    card = make_card(
        width=box_w,
        height=badge_height,
        fill_color=BG_CARD,
        border_color=BORDER_SUBTLE,
        corner_radius=0.14,
        stroke_width=1.4,
        with_shadow=True,
    )
    img.move_to(card[-1].get_center())
    return Group(card, img)
