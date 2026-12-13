"""Generate random minimalist geometric butterflies made of straight black lines."""

from .generator import Butterfly, ButterflyConfig, generate_butterflies, generate_butterfly
from .geometry import Point, Segment
from .render import RenderOptions, render_grid_png, render_grid_svg, render_png, render_svg, save

__all__ = [
    "Butterfly",
    "ButterflyConfig",
    "Point",
    "RenderOptions",
    "Segment",
    "generate_butterflies",
    "generate_butterfly",
    "render_grid_png",
    "render_grid_svg",
    "render_png",
    "render_svg",
    "save",
]

__version__ = "0.1.0"
