import xml.etree.ElementTree as ET

import pytest
from PIL import Image

from geometric_butterflies import (
    RenderOptions,
    generate_butterfly,
    generate_butterflies,
    render_grid_png,
    render_grid_svg,
    render_png,
    render_svg,
    save,
)

SVG_NS = "{http://www.w3.org/2000/svg}"


@pytest.fixture
def butterfly():
    return generate_butterfly(seed=11)


def test_svg_is_valid_and_has_one_line_per_segment(butterfly):
    root = ET.fromstring(render_svg(butterfly, width=500, height=400))
    assert root.tag == f"{SVG_NS}svg"
    assert root.get("width") == "500" and root.get("height") == "400"
    lines = root.findall(f".//{SVG_NS}line")
    assert len(lines) == len(butterfly.segments)


def test_svg_white_background_black_lines(butterfly):
    root = ET.fromstring(render_svg(butterfly))
    rect = root.find(f"{SVG_NS}rect")
    assert rect.get("fill") == "#ffffff"
    group = root.find(f"{SVG_NS}g")
    assert group.get("stroke") == "#000000"
    assert group.get("fill") == "none"


def test_svg_lines_within_margins(butterfly):
    opts = RenderOptions(width=600, height=600, margin=0.1)
    root = ET.fromstring(render_svg(butterfly, opts))
    for line in root.iter(f"{SVG_NS}line"):
        for attr in ("x1", "x2", "y1", "y2"):
            assert 60 - 0.01 <= float(line.get(attr)) <= 540 + 0.01


def test_overrides_apply_on_top_of_options(butterfly):
    svg = render_svg(butterfly, RenderOptions(color="#ff0000"), stroke_width=7)
    assert 'stroke="#ff0000"' in svg and 'stroke-width="7"' in svg


def test_png_image(butterfly):
    img = render_png(butterfly, width=300, height=200)
    assert isinstance(img, Image.Image)
    assert img.size == (300, 200)
    colors = img.convert("L").getcolors(maxcolors=256 * 256)
    darkest = min(v for _, v in colors)
    # Mostly white with some black lines.
    white = sum(n for n, v in colors if v > 245)
    assert white > 0.6 * 300 * 200
    assert darkest < 40
    # Corners are background.
    assert img.getpixel((0, 0)) == (255, 255, 255)


def test_png_without_supersampling(butterfly):
    img = render_png(butterfly, width=100, height=100, supersample=1)
    assert img.size == (100, 100)


def test_grid_rendering():
    batch = generate_butterflies(5, seed=1)
    root = ET.fromstring(render_grid_svg(batch, columns=3, width=100, height=120))
    assert root.get("width") == "300" and root.get("height") == "240"
    assert len(root.findall(f".//{SVG_NS}line")) == sum(len(b.segments) for b in batch)
    assert render_grid_png(batch, columns=2, width=50, height=50).size == (100, 150)
    with pytest.raises(ValueError):
        render_grid_svg(batch, columns=0)


@pytest.mark.parametrize("suffix", [".svg", ".png", ".jpg"])
def test_save(tmp_path, butterfly, suffix):
    path = save(butterfly, tmp_path / f"b{suffix}", width=120, height=120)
    assert path.exists() and path.stat().st_size > 0
    if suffix == ".svg":
        ET.parse(path)
    else:
        assert Image.open(path).size == (120, 120)


def test_butterfly_convenience_methods(tmp_path, butterfly):
    assert butterfly.to_svg() == render_svg(butterfly)
    assert butterfly.to_png(width=64, height=64).size == (64, 64)
    butterfly.save(tmp_path / "x.svg")
    assert (tmp_path / "x.svg").exists()


@pytest.mark.parametrize(
    "kwargs",
    [{"width": 0}, {"height": -1}, {"stroke_width": 0}, {"margin": 0.5}, {"supersample": 0}],
)
def test_invalid_render_options(kwargs):
    with pytest.raises(ValueError):
        RenderOptions(**kwargs)
