"""Command-line interface: ``geometric-butterflies`` / ``python -m geometric_butterflies``."""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from . import __version__
from .generator import ButterflyConfig, generate_butterfly
from .render import RenderOptions, render_grid_png, render_grid_svg, save


def _probability(value: str) -> float:
    v = float(value)
    if not 0 <= v <= 1:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return v


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="geometric-butterflies",
        description="Generate random minimalist geometric butterflies as SVG or PNG images.",
    )
    parser.add_argument("-n", "--count", type=int, default=1, help="number of butterflies (default: 1)")
    parser.add_argument("-s", "--seed", type=int, default=None, help="seed for reproducible output")
    parser.add_argument(
        "-o", "--output-dir", type=Path, default=Path("."), help="directory to write images to"
    )
    parser.add_argument(
        "-f", "--format", choices=("png", "svg"), default="png", help="output format (default: png)"
    )
    parser.add_argument("--prefix", default="butterfly", help="filename prefix (default: butterfly)")
    parser.add_argument("--size", type=int, default=800, help="image width and height in pixels")
    parser.add_argument("--stroke-width", type=float, default=3.0, help="line width in pixels")
    parser.add_argument("--color", default="#000000", help="line colour (default: #000000)")
    parser.add_argument(
        "--background", default="#ffffff", help="background colour (default: #ffffff)"
    )
    parser.add_argument(
        "--grid",
        type=int,
        metavar="COLUMNS",
        default=None,
        help="write all butterflies to a single sheet with this many columns",
    )
    parser.add_argument(
        "--antennae", type=_probability, default=None, help="probability of drawing antennae (0-1)"
    )
    parser.add_argument(
        "--merge", type=_probability, default=None,
        help="probability of merging adjacent facets (0-1); higher means fewer lines",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.count < 1:
        parser.error("--count must be at least 1")
    if args.size < 1:
        parser.error("--size must be positive")
    if args.stroke_width <= 0:
        parser.error("--stroke-width must be positive")
    if args.grid is not None and args.grid < 1:
        parser.error("--grid must be at least 1")

    overrides = {}
    if args.antennae is not None:
        overrides["antennae_probability"] = args.antennae
    if args.merge is not None:
        overrides["edge_drop_probability"] = args.merge
    config = ButterflyConfig(**overrides)
    options = RenderOptions(
        width=args.size,
        height=args.size,
        stroke_width=args.stroke_width,
        color=args.color,
        background=args.background,
    )

    master = random.Random(args.seed) if args.seed is not None else random.SystemRandom()
    butterflies = [generate_butterfly(master.randrange(2**32), config) for _ in range(args.count)]

    args.output_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    if args.grid:
        path = args.output_dir / f"{args.prefix}_grid.{args.format}"
        if args.format == "svg":
            path.write_text(render_grid_svg(butterflies, args.grid, options), encoding="utf-8")
        else:
            render_grid_png(butterflies, args.grid, options).save(path)
        written.append(path)
    else:
        for b in butterflies:
            path = args.output_dir / f"{args.prefix}_{b.seed}.{args.format}"
            written.append(save(b, path, options))

    for path in written:
        print(path)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
