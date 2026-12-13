"""Small, dependency-free 2D geometry helpers.

Coordinates follow the SVG/image convention: ``x`` grows to the right and
``y`` grows downwards. Angles are in degrees, measured from the positive x
axis, so a *negative* angle points up and a *positive* angle points down.
"""

from __future__ import annotations

import math
from typing import Iterable, NamedTuple, Sequence, Tuple

EPSILON = 1e-9


class Point(NamedTuple):
    """An immutable 2D point."""

    x: float
    y: float

    def mirrored(self) -> "Point":
        """Return the point reflected across the vertical axis ``x = 0``."""
        return Point(-self.x, self.y)


Segment = Tuple[Point, Point]
Bounds = Tuple[float, float, float, float]


def polar(origin: Point, angle_deg: float, radius: float) -> Point:
    """Return the point ``radius`` away from ``origin`` in direction ``angle_deg``."""
    theta = math.radians(angle_deg)
    return Point(origin.x + radius * math.cos(theta), origin.y + radius * math.sin(theta))


def angle_from(origin: Point, point: Point) -> float:
    """Angle in degrees of ``point`` as seen from ``origin``, in ``(-180, 180]``."""
    return math.degrees(math.atan2(point.y - origin.y, point.x - origin.x))


def distance(a: Point, b: Point) -> float:
    """Euclidean distance between two points."""
    return math.hypot(b.x - a.x, b.y - a.y)


def _cross(o: Point, a: Point, b: Point) -> float:
    return (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x)


def _same_point(a: Point, b: Point, tol: float = 1e-6) -> bool:
    return abs(a.x - b.x) <= tol and abs(a.y - b.y) <= tol


def _on_segment(p: Point, a: Point, b: Point, tol: float) -> bool:
    return (
        min(a.x, b.x) - tol <= p.x <= max(a.x, b.x) + tol
        and min(a.y, b.y) - tol <= p.y <= max(a.y, b.y) + tol
    )


def segments_cross(s1: Segment, s2: Segment, tol: float = 1e-7) -> bool:
    """Return True if two segments intersect anywhere other than a shared endpoint.

    Segments that merely touch at a common endpoint (as edges of a planar
    drawing do) are *not* considered crossing. Collinear overlaps, T-junctions
    and proper crossings are.
    """
    a, b = s1
    c, d = s2

    shared = [(p, q) for p in (a, b) for q in (c, d) if _same_point(p, q)]
    if len(shared) >= 2:
        return True  # identical (or reversed) segments overlap completely

    d1 = _cross(c, d, a)
    d2 = _cross(c, d, b)
    d3 = _cross(a, b, c)
    d4 = _cross(a, b, d)

    if shared:
        # Touching at one endpoint is fine unless the segments are collinear
        # and overlap beyond that point.
        if abs(d1) <= tol and abs(d2) <= tol:
            p = shared[0][0]
            other1 = b if _same_point(a, p) else a
            other2 = d if _same_point(c, p) else c
            v1 = (other1.x - p.x, other1.y - p.y)
            v2 = (other2.x - p.x, other2.y - p.y)
            return v1[0] * v2[0] + v1[1] * v2[1] > 0
        return False

    if ((d1 > tol and d2 < -tol) or (d1 < -tol and d2 > tol)) and (
        (d3 > tol and d4 < -tol) or (d3 < -tol and d4 > tol)
    ):
        return True

    if abs(d1) <= tol and _on_segment(a, c, d, tol):
        return True
    if abs(d2) <= tol and _on_segment(b, c, d, tol):
        return True
    if abs(d3) <= tol and _on_segment(c, a, b, tol):
        return True
    if abs(d4) <= tol and _on_segment(d, a, b, tol):
        return True
    return False


def is_planar(segments: Sequence[Segment]) -> bool:
    """Return True if no two segments cross (they may share endpoints)."""
    for i in range(len(segments)):
        for j in range(i + 1, len(segments)):
            if segments_cross(segments[i], segments[j]):
                return False
    return True


def bounds(points: Iterable[Point]) -> Bounds:
    """Return ``(min_x, min_y, max_x, max_y)`` of a non-empty collection of points."""
    pts = list(points)
    if not pts:
        raise ValueError("bounds() requires at least one point")
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def fit_segments(
    segments: Sequence[Segment],
    box: Bounds,
) -> list:
    """Uniformly scale and translate ``segments`` so they fit centred in ``box``.

    ``box`` is ``(left, top, right, bottom)``. The aspect ratio of the drawing
    is preserved.
    """
    if not segments:
        return []
    min_x, min_y, max_x, max_y = bounds(p for seg in segments for p in seg)
    left, top, right, bottom = box
    box_w, box_h = right - left, bottom - top
    w = max(max_x - min_x, EPSILON)
    h = max(max_y - min_y, EPSILON)
    scale = min(box_w / w, box_h / h)
    off_x = left + (box_w - w * scale) / 2 - min_x * scale
    off_y = top + (box_h - h * scale) / 2 - min_y * scale

    def tf(p: Point) -> Point:
        return Point(p.x * scale + off_x, p.y * scale + off_y)

    return [(tf(a), tf(b)) for a, b in segments]
