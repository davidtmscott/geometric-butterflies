import pytest

from geometric_butterflies import Butterfly, ButterflyConfig, generate_butterflies, generate_butterfly
from geometric_butterflies.geometry import Point, is_planar

SEEDS = range(40)


def _canonical(segments):
    """Order-independent representation of a set of segments."""
    return {tuple(sorted((round(a.x, 6), round(a.y, 6)) for a in seg)) for seg in segments}


def test_returns_butterfly_with_segments():
    b = generate_butterfly(seed=1)
    assert isinstance(b, Butterfly)
    assert b.seed == 1
    assert len(b.segments) > 20
    assert all(isinstance(p, Point) for seg in b.segments for p in seg)


def test_same_seed_is_deterministic():
    assert generate_butterfly(seed=42).segments == generate_butterfly(seed=42).segments


def test_different_seeds_differ():
    assert generate_butterfly(seed=1).segments != generate_butterfly(seed=2).segments


def test_random_seed_is_recorded_and_reproducible():
    b = generate_butterfly()
    assert isinstance(b.seed, int)
    assert generate_butterfly(seed=b.seed).segments == b.segments


@pytest.mark.parametrize("seed", SEEDS)
def test_drawing_is_planar(seed):
    """No two lines may cross: the drawing is a clean faceted line-art."""
    b = generate_butterfly(seed=seed)
    assert is_planar(list(b.wing_segments) + list(b.body_segments))
    assert is_planar(b.segments)


@pytest.mark.parametrize("seed", SEEDS)
def test_drawing_is_mirror_symmetric(seed):
    b = generate_butterfly(seed=seed)
    mirrored = [(a.mirrored(), c.mirrored()) for a, c in b.segments]
    assert _canonical(mirrored) == _canonical(b.segments)


@pytest.mark.parametrize("seed", SEEDS)
def test_wings_stay_outside_body(seed):
    b = generate_butterfly(seed=seed)
    half_width = max(abs(p.x) for seg in b.body_segments for p in seg)
    for seg in b.wing_segments:
        xs = [p.x for p in seg]
        assert all(x >= half_width - 1e-9 for x in xs) or all(x <= -half_width + 1e-9 for x in xs)


@pytest.mark.parametrize("seed", SEEDS)
def test_has_upper_and_lower_wings(seed):
    """Wings extend both above and below the point where they meet the body."""
    b = generate_butterfly(seed=seed)
    ys = [p.y for seg in b.wing_segments for p in seg]
    assert min(ys) < 0 < max(ys)
    min_x, _, max_x, _ = b.bounds()
    assert min_x == pytest.approx(-max_x)


def test_no_antennae_when_disabled():
    config = ButterflyConfig(antennae_probability=0)
    for seed in range(10):
        assert generate_butterfly(seed, config).antenna_segments == ()


def test_antennae_when_forced():
    config = ButterflyConfig(antennae_probability=1)
    with_antennae = [generate_butterfly(seed, config).antenna_segments for seed in range(10)]
    assert sum(1 for a in with_antennae if a) >= 8
    for a in with_antennae:
        if a:
            assert len(a) == 4


def test_merging_facets_reduces_line_count():
    dense = ButterflyConfig(edge_drop_probability=0, antennae_probability=0)
    sparse = ButterflyConfig(edge_drop_probability=1, antennae_probability=0)
    n_dense = sum(len(generate_butterfly(s, dense).segments) for s in range(20))
    n_sparse = sum(len(generate_butterfly(s, sparse).segments) for s in range(20))
    assert n_sparse < n_dense


def test_more_vertices_more_lines():
    small = ButterflyConfig(forewing_vertices=(2, 2), hindwing_vertices=(1, 1), inner_points=(1, 1))
    large = ButterflyConfig(forewing_vertices=(6, 6), hindwing_vertices=(5, 5), inner_points=(3, 3))
    n_small = sum(len(generate_butterfly(s, small).wing_segments) for s in range(10))
    n_large = sum(len(generate_butterfly(s, large).wing_segments) for s in range(10))
    assert n_large > n_small


def test_points_and_bounds():
    b = generate_butterfly(seed=3)
    pts = b.points
    assert len(pts) == len(set(pts))
    min_x, min_y, max_x, max_y = b.bounds()
    assert all(min_x <= p.x <= max_x and min_y <= p.y <= max_y for p in pts)


def test_generate_butterflies():
    batch = generate_butterflies(5, seed=9)
    assert len(batch) == 5
    assert len({b.seed for b in batch}) == 5
    assert [b.segments for b in batch] == [b.segments for b in generate_butterflies(5, seed=9)]
    assert generate_butterflies(0) == []
    with pytest.raises(ValueError):
        generate_butterflies(-1)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"forewing_vertices": (5, 3)},
        {"forewing_vertices": (1, 3)},
        {"hindwing_vertices": (0, 2)},
        {"inner_points": (0, 2)},
        {"inner_depth": (0.5, 1.2)},
        {"hindwing_scale": (0, 0.5)},
        {"jitter": 0.7},
        {"edge_drop_probability": 1.5},
        {"antennae_probability": -0.1},
        {"max_attempts": 0},
    ],
)
def test_invalid_config_rejected(kwargs):
    with pytest.raises(ValueError):
        ButterflyConfig(**kwargs)


def test_gives_up_after_max_attempts(monkeypatch):
    import geometric_butterflies.generator as gen

    monkeypatch.setattr(gen, "_attempt", lambda rng, config: None)
    with pytest.raises(RuntimeError, match="seed=5"):
        gen.generate_butterfly(seed=5, config=ButterflyConfig(max_attempts=3))
