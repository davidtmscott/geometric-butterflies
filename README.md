# geometric-butterflies

Generate random, minimalist **geometric butterflies**: low-poly line art made of
straight black lines on a white background. Every butterfly is unique,
perfectly symmetric, and reproducible from a seed.

![A gallery of generated butterflies](docs/images/gallery.png)

## Features

- Random wing shapes, facet layouts, body proportions and optional antennae
- Clean line art: lines never cross; they only meet at shared corners
- Exact left/right mirror symmetry
- Reproducible output from an integer seed
- Vector **SVG** output with no dependencies, plus anti-aliased **PNG/JPEG/WebP** through Pillow
- Grid "contact sheets" of many butterflies in one image
- Python API and command-line tool

## Installation

Requires Python 3.11+.

```bash
pip install git+https://github.com/davidtmscott/geometric-butterflies.git
```

For development:

```bash
git clone https://github.com/davidtmscott/geometric-butterflies.git
cd geometric-butterflies
pip install -e ".[dev]"
```

## Quick start

```python
from geometric_butterflies import generate_butterfly

butterfly = generate_butterfly(seed=2024)
butterfly.save("butterfly.png")   # raster, format chosen by the file extension
butterfly.save("butterfly.svg")   # vector
```

![A single butterfly](docs/images/butterfly.png)

Leave out `seed` to get a new random butterfly. The seed that was used is
recorded on `butterfly.seed`, so you can make any favourite again.

### Rendering options

```python
from geometric_butterflies import RenderOptions, render_png, render_svg

svg_text = render_svg(butterfly, width=1200, height=1000, stroke_width=4)
image = render_png(butterfly, RenderOptions(width=600, height=600, margin=0.05))  # PIL.Image
image.show()
```

| Option         | Default     | Description                                          |
| -------------- | ----------- | ---------------------------------------------------- |
| `width`        | `800`       | Image width in pixels                                |
| `height`       | `800`       | Image height in pixels                               |
| `stroke_width` | `3.0`       | Line width in pixels                                 |
| `margin`       | `0.08`      | Empty border, as a fraction of the smaller dimension |
| `background`   | `"#ffffff"` | Background colour                                    |
| `color`        | `"#000000"` | Line colour                                          |
| `supersample`  | `4`         | PNG anti-aliasing factor                             |

### Controlling the style

`ButterflyConfig` sets how butterflies are generated:

```python
from geometric_butterflies import ButterflyConfig, generate_butterflies, render_grid_png

config = ButterflyConfig(
    antennae_probability=1.0,     # always draw antennae
    edge_drop_probability=0.6,    # merge more facets, so fewer lines
)
butterflies = generate_butterflies(4, seed=3, config=config)
render_grid_png(butterflies, columns=4, width=300, height=300, stroke_width=5).save("bold.png")
```

![Bold butterflies with antennae](docs/images/bold.png)

| Field                    | Default        | Description                                                  |
| ------------------------ | -------------- | ------------------------------------------------------------ |
| `forewing_vertices`      | `(3, 5)`       | Range of outline corners on the upper wing                   |
| `hindwing_vertices`      | `(2, 4)`       | Range of outline corners on the lower wing                   |
| `inner_points`           | `(1, 3)`       | Range of interior facet points per wing                      |
| `inner_depth`            | `(0.35, 0.7)`  | How far interior points sit between the body and the edge    |
| `hindwing_scale`         | `(0.6, 0.85)`  | Lower-wing size relative to the upper wing                   |
| `jitter`                 | `0.12`         | Random variation of the wing outline                         |
| `edge_drop_probability`  | `0.3`          | Chance of merging two adjacent triangles into one facet      |
| `split_root_probability` | `0.5`          | Chance the two wings attach at separate points on the body   |
| `antennae_probability`   | `0.5`          | Chance of drawing antennae                                   |
| `body_width`             | `(0.04, 0.07)` | Body half-width relative to wing length                      |
| `max_attempts`           | `200`          | Retries allowed to find a drawing with no crossing lines     |

### Working with the geometry

A `Butterfly` is a set of straight line segments, so you can send it to a
plotter, a laser cutter or your own renderer:

```python
for (x1, y1), (x2, y2) in butterfly.segments:
    ...

butterfly.wing_segments     # wing lines only
butterfly.body_segments     # body outline
butterfly.antenna_segments  # empty if the butterfly has no antennae
butterfly.bounds()          # (min_x, min_y, max_x, max_y)
```

Coordinates use the image convention (y points down), with the body centred on `x = 0`.

## Command line

```bash
# One random PNG in the current directory
geometric-butterflies

# Ten reproducible SVGs in ./out
geometric-butterflies -n 10 --seed 42 -f svg -o out

# A 4x3 contact sheet with thicker lines
geometric-butterflies -n 12 --grid 4 --size 400 --stroke-width 4 -o out
```

You can also run `python -m geometric_butterflies`. Run with `--help` to see every option:

| Option               | Description                                              |
| -------------------- | -------------------------------------------------------- |
| `-n, --count`        | Number of butterflies (default 1)                        |
| `-s, --seed`         | Seed for reproducible output                             |
| `-o, --output-dir`   | Output directory (default `.`)                           |
| `-f, --format`       | `png` or `svg` (default `png`)                           |
| `--prefix`           | Filename prefix (default `butterfly`)                    |
| `--size`             | Image width and height in pixels (default 800)           |
| `--stroke-width`     | Line width in pixels (default 3)                         |
| `--color`            | Line colour (default `#000000`)                          |
| `--background`       | Background colour (default `#ffffff`)                    |
| `--grid COLUMNS`     | Put all butterflies on one sheet                         |
| `--antennae P`       | Probability of antennae, 0–1                             |
| `--merge P`          | Probability of merging facets, 0–1 (higher means fewer lines) |

## How it works

Only the right half of the butterfly is generated; it is then mirrored.

1. **Body.** An elongated hexagon centred on the vertical axis.
2. **Wing outlines.** Each wing is a star-shaped polygon around a *root*
   point on the edge of the body. Its corners are sampled at increasing
   angles around the root. The radii follow a randomised profile, so the
   upper wing gets a pointed tip and the lower wing a rounded lobe.
3. **Facets.** A few interior points are placed inside each wing. Lines fan
   out from the root to those points, and the band between them and the
   outline is triangulated.
4. **Simplification.** Some diagonals are removed at random, which merges
   triangles into quadrilaterals for a less regular look.
5. **Validation.** Every segment pair is tested for intersection. A
   candidate with any crossing, overlap or T-junction is thrown away and
   regenerated.

## Development

```bash
pip install -e ".[dev]"
pytest
```

The tests check geometry helpers, determinism, planarity, mirror symmetry,
configuration validation, SVG/PNG output and the CLI.

## License

[MIT](LICENSE)
