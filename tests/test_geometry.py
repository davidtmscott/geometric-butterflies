import math

import pytest

from geometric_butterflies.geometry import (
    Point,
    angle_from,
    bounds,
    distance,
    fit_segments,
    is_planar,
    polar,
    segments_cross,
)


def test_point_mirrored():
    assert Point(3, 4).mirrored() == Point(-3, 4)


def test_polar_and_angle_roundtrip():
    origin = Point(1, 2)
    p = polar(origin, -45, math.sqrt(2))
    assert p.x == pytest.approx(2)
    assert p.y == pytest.approx(1)
    assert angle_from(origin, p) == pytest.approx(-45)
    assert distance(origin, p) == pytest.approx(math.sqrt(2))


@pytest.mark.parametrize(
    "s1, s2, expected",
    [
        # proper X crossing
        ((Point(0, 0), Point(2, 2)), (Point(0, 2), Point(2, 0)), True),
        # disjoint parallel
        ((Point(0, 0), Point(2, 0)), (Point(0, 1), Point(2, 1)), False),
        # sharing an endpoint only
        ((Point(0, 0), Point(1, 1)), (Point(1, 1), Point(2, 0)), False),
        # T-junction: endpoint touches the middle of another segment
        ((Point(0, 0), Point(2, 0)), (Point(1, 0), Point(1, 1)), True),
        # collinear, overlapping
        ((Point(0, 0), Point(2, 0)), (Point(1, 0), Point(3, 0)), True),
        # collinear, touching at a shared endpoint and pointing away
        ((Point(0, 0), Point(1, 0)), (Point(1, 0), Point(2, 0)), False),
        # collinear, sharing an endpoint and folding back over each other
        ((Point(0, 0), Point(2, 0)), (Point(0, 0), Point(1, 0)), True),
        # identical segment
        ((Point(0, 0), Point(1, 1)), (Point(1, 1), Point(0, 0)), True),
        # collinear but separate
        ((Point(0, 0), Point(1, 0)), (Point(2, 0), Point(3, 0)), False),
    ],
)
def test_segments_cross(s1, s2, expected):
    assert segments_cross(s1, s2) is expected
    assert segments_cross(s2, s1) is expected


def test_is_planar():
    square = [
        (Point(0, 0), Point(1, 0)),
        (Point(1, 0), Point(1, 1)),
        (Point(1, 1), Point(0, 1)),
        (Point(0, 1), Point(0, 0)),
        (Point(0, 0), Point(1, 1)),
    ]
    assert is_planar(square)
    assert not is_planar(square + [(Point(1, 0), Point(0, 1))])


def test_bounds():
    assert bounds([Point(1, 5), Point(-2, 3), Point(4, -1)]) == (-2, -1, 4, 5)
    with pytest.raises(ValueError):
        bounds([])


def test_fit_segments_preserves_aspect_and_centres():
    segs = [(Point(0, 0), Point(10, 5))]
    (a, b), = fit_segments(segs, (0, 0, 100, 100))
    # Width limits the scale (x10); height becomes 50 and is centred vertically.
    assert (a.x, b.x) == pytest.approx((0, 100))
    assert (a.y, b.y) == pytest.approx((25, 75))


def test_fit_segments_empty():
    assert fit_segments([], (0, 0, 1, 1)) == []
