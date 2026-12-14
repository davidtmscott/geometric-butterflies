import subprocess
import sys

import pytest
from PIL import Image

from geometric_butterflies.cli import main


def test_writes_png_files(tmp_path, capsys):
    assert main(["-n", "3", "--seed", "1", "-o", str(tmp_path), "--size", "100"]) == 0
    files = sorted(tmp_path.glob("butterfly_*.png"))
    assert len(files) == 3
    assert Image.open(files[0]).size == (100, 100)
    assert len(capsys.readouterr().out.strip().splitlines()) == 3


def test_seed_is_reproducible(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    main(["-n", "2", "--seed", "7", "-o", str(a), "-f", "svg"])
    main(["-n", "2", "--seed", "7", "-o", str(b), "-f", "svg"])
    names_a = sorted(p.name for p in a.iterdir())
    assert names_a == sorted(p.name for p in b.iterdir())
    for name in names_a:
        assert (a / name).read_text() == (b / name).read_text()


@pytest.mark.parametrize("fmt", ["svg", "png"])
def test_grid(tmp_path, fmt):
    main(["-n", "4", "--grid", "2", "-o", str(tmp_path), "-f", fmt, "--prefix", "sheet", "--size", "50"])
    assert [p.name for p in tmp_path.iterdir()] == [f"sheet_grid.{fmt}"]


def test_style_options(tmp_path):
    main(["--seed", "3", "-o", str(tmp_path), "-f", "svg", "--stroke-width", "6",
          "--antennae", "0", "--merge", "0.5"])
    svg = next(tmp_path.glob("*.svg")).read_text()
    assert 'stroke-width="6"' in svg


def test_colour_options(tmp_path):
    main(["--seed", "4", "-o", str(tmp_path), "-f", "svg", "--color", "#336699", "--background", "#fafafa"])
    svg = next(tmp_path.glob("*.svg")).read_text()
    assert 'stroke="#336699"' in svg
    assert 'fill="#fafafa"' in svg


def test_colour_options_png(tmp_path):
    main(["--seed", "4", "-o", str(tmp_path), "--size", "50", "--background", "#ff0000"])
    img = Image.open(next(tmp_path.glob("*.png")))
    assert img.getpixel((0, 0)) == (255, 0, 0)


@pytest.mark.parametrize(
    "argv",
    [["-n", "0"], ["--size", "0"], ["--grid", "0"], ["--antennae", "2"], ["--stroke-width", "0"],
     ["-f", "gif"]],
)
def test_invalid_arguments(argv, tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(argv + ["-o", str(tmp_path)])
    assert exc.value.code == 2


def test_module_entry_point(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "geometric_butterflies", "--seed", "2", "-o", str(tmp_path), "-f", "svg"],
        capture_output=True, text=True, check=True,
    )
    assert result.stdout.strip().endswith(".svg")
