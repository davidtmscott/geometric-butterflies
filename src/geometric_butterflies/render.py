"""Render butterflies as minimalist black-on-white SVG or PNG images."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, List, Optional, Sequence, Union

from .geometry import Point, Segment, fit_segments

if TYPE_CHECKING:  # pragma: no cover
    from PIL import Image

    from .generator import Butterfly

PathLike = Union[str, "os.PathLike[str]"]


@dataclass(frozen=True)
class RenderOptions:
    """Appearance of a rendered image.

    ``stroke_width`` is in output pixels. ``margin`` is a fraction of the
    smaller image dimension left empty around the drawing.
    """

    width: int = 800
    height: int = 800
    stroke_width: float = 3.0
    margin: float = 0.08
    background: str = "#ffffff"
    color: str = "#000000"
    #: PNG only: supersampling factor used for anti-aliasing.
    supersample: int = 4

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("width and height must be positive")
        if self.stroke_width <= 0:
            raise ValueError("stroke_width must be positive")
        if not 0 <= self.margin < 0.5:
            raise ValueError("margin must be in [0, 0.5)")
        if self.supersample < 1:
            raise ValueError("supersample must be >= 1")


def _options(options: Optional[RenderOptions], overrides: dict) -> RenderOptions:
    base = options or RenderOptions()
    return replace(base, **overrides) if overrides else base


def _layout(butterfly: "Butterfly", opts: RenderOptions) -> List[Segment]:
    m = opts.margin * min(opts.width, opts.height)
    return fit_segments(butterfly.segments, (m, m, opts.width - m, opts.height - m))


def _grid_layout(
    butterflies: Sequence["Butterfly"], columns: int, opts: RenderOptions
) -> tuple:
    if columns < 1:
        raise ValueError("columns must be >= 1")
    rows = max(1, math.ceil(len(butterflies) / columns))
    total_w, total_h = opts.width * columns, opts.height * rows
    segments: List[Segment] = []
    for idx, b in enumerate(butterflies):
        r, c = divmod(idx, columns)
        m = opts.margin * min(opts.width, opts.height)
        box = (
            c * opts.width + m,
            r * opts.height + m,
            (c + 1) * opts.width - m,
            (r + 1) * opts.height - m,
        )
        segments.extend(fit_segments(b.segments, box))
    return segments, total_w, total_h


def _fmt(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _svg(segments: Sequence[Segment], width: int, height: int, opts: RenderOptions) -> str:
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        f'  <rect width="100%" height="100%" fill="{opts.background}"/>',
        f'  <g stroke="{opts.color}" stroke-width="{_fmt(opts.stroke_width)}" '
        'stroke-linecap="round" stroke-linejoin="round" fill="none">',
    ]
    for a, b in segments:
        lines.append(
            f'    <line x1="{_fmt(a.x)}" y1="{_fmt(a.y)}" x2="{_fmt(b.x)}" y2="{_fmt(b.y)}"/>'
        )
    lines += ["  </g>", "</svg>", ""]
    return "\n".join(lines)


def _png(segments: Sequence[Segment], width: int, height: int, opts: RenderOptions) -> "Image.Image":
    from PIL import Image, ImageDraw

    s = opts.supersample
    img = Image.new("RGB", (width * s, height * s), opts.background)
    draw = ImageDraw.Draw(img)
    w = max(1, round(opts.stroke_width * s))
    radius = w / 2
    for a, b in segments:
        p, q = (a.x * s, a.y * s), (b.x * s, b.y * s)
        draw.line([p, q], fill=opts.color, width=w)
        for x, y in (p, q):  # round caps / joins
            draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=opts.color)
    if s > 1:
        img = img.resize((width, height), Image.LANCZOS)
    return img


def render_svg(butterfly: "Butterfly", options: Optional[RenderOptions] = None, **overrides) -> str:
    """Render a butterfly to an SVG document string.

    Any :class:`RenderOptions` field may be passed as a keyword override,
    e.g. ``render_svg(b, stroke_width=5)``.
    """
    opts = _options(options, overrides)
    return _svg(_layout(butterfly, opts), opts.width, opts.height, opts)


def render_png(
    butterfly: "Butterfly", options: Optional[RenderOptions] = None, **overrides
) -> "Image.Image":
    """Render a butterfly to an anti-aliased :class:`PIL.Image.Image`."""
    opts = _options(options, overrides)
    return _png(_layout(butterfly, opts), opts.width, opts.height, opts)


def render_grid_svg(
    butterflies: Sequence["Butterfly"],
    columns: int = 4,
    options: Optional[RenderOptions] = None,
    **overrides,
) -> str:
    """Render several butterflies in a grid; each cell is ``width`` x ``height``."""
    opts = _options(options, overrides)
    segments, w, h = _grid_layout(butterflies, columns, opts)
    return _svg(segments, w, h, opts)


def render_grid_png(
    butterflies: Sequence["Butterfly"],
    columns: int = 4,
    options: Optional[RenderOptions] = None,
    **overrides,
) -> "Image.Image":
    """Render several butterflies in a grid as a single PIL image."""
    opts = _options(options, overrides)
    segments, w, h = _grid_layout(butterflies, columns, opts)
    return _png(segments, w, h, opts)


def save(
    butterfly: "Butterfly", path: PathLike, options: Optional[RenderOptions] = None, **overrides
) -> Path:
    """Save a butterfly to ``path``; the format is chosen from the extension.

    ``.svg`` writes vector output; anything Pillow understands (``.png``,
    ``.jpg``, ``.webp`` ...) writes a raster image.
    """
    path = Path(path)
    if path.suffix.lower() == ".svg":
        path.write_text(render_svg(butterfly, options, **overrides), encoding="utf-8")
    else:
        render_png(butterfly, options, **overrides).save(path)
    return path


__all__ = [
    "Point",
    "RenderOptions",
    "render_grid_png",
    "render_grid_svg",
    "render_png",
    "render_svg",
    "save",
]
