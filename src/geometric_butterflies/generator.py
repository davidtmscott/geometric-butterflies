"""Random geometric butterfly generation.

A butterfly is built for the right-hand side only and then mirrored, which
guarantees perfect bilateral symmetry.

Each wing is a star-shaped polygon fanned out from a *root* on the edge of
the body. The polygon is subdivided into facets in two layers:

* an inner layer, fanned from the root to a chain of interior points, and
* an outer strip, triangulated between that interior chain and the wing
  outline.

Some of the strip diagonals are then removed at random so that triangles
merge into quadrilaterals, giving the irregular low-poly look of the
reference drawings. Every candidate is checked for crossing lines and
regenerated if it is not a clean planar drawing.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Optional, Sequence, Set, Tuple

from .geometry import Bounds, Point, Segment, angle_from, bounds, is_planar, polar, segments_cross

IntRange = Tuple[int, int]
FloatRange = Tuple[float, float]

#: Nominal forewing length; drawings are rescaled when rendered so this only
#: fixes the internal units.
WING_LENGTH = 100.0


@dataclass(frozen=True)
class ButterflyConfig:
    """Tunable parameters for :func:`generate_butterfly`.

    All ``*_range`` style tuples are inclusive ``(low, high)`` bounds from
    which a value is drawn uniformly for each butterfly.
    """

    #: Number of outline vertices on the forewing (excluding the root).
    forewing_vertices: IntRange = (3, 5)
    #: Number of outline vertices on the hindwing (excluding the root and the
    #: junction point it shares with the forewing).
    hindwing_vertices: IntRange = (2, 4)
    #: Number of interior facet points per wing.
    inner_points: IntRange = (1, 3)
    #: How far interior points sit between the root (0) and the outline (1).
    inner_depth: FloatRange = (0.35, 0.7)
    #: Hindwing size relative to the forewing.
    hindwing_scale: FloatRange = (0.6, 0.85)
    #: Random variation applied to outline radii (0 = smooth profile).
    jitter: float = 0.12
    #: Probability of removing each removable diagonal (merging facets).
    edge_drop_probability: float = 0.3
    #: Probability that the forewing and hindwing attach at different points
    #: on the body instead of a single shared root.
    split_root_probability: float = 0.5
    #: Probability of drawing antennae.
    antennae_probability: float = 0.5
    #: Body half-width relative to the forewing length.
    body_width: FloatRange = (0.04, 0.07)
    #: Maximum number of attempts before giving up on a planar drawing.
    max_attempts: int = 200

    def __post_init__(self) -> None:
        for name in ("forewing_vertices", "hindwing_vertices", "inner_points"):
            lo, hi = getattr(self, name)
            if lo > hi:
                raise ValueError(f"{name}: low ({lo}) must not exceed high ({hi})")
        if self.forewing_vertices[0] < 2:
            raise ValueError("forewing_vertices must be at least 2")
        if self.hindwing_vertices[0] < 1:
            raise ValueError("hindwing_vertices must be at least 1")
        if self.inner_points[0] < 1:
            raise ValueError("inner_points must be at least 1")
        for name in ("inner_depth", "hindwing_scale", "body_width"):
            lo, hi = getattr(self, name)
            if not 0 < lo <= hi:
                raise ValueError(f"{name}: expected 0 < low <= high, got {(lo, hi)}")
        if self.inner_depth[1] >= 1:
            raise ValueError("inner_depth must be < 1 so interior points stay inside the wing")
        if not 0 <= self.jitter < 0.5:
            raise ValueError("jitter must be in [0, 0.5)")
        for name in ("edge_drop_probability", "split_root_probability", "antennae_probability"):
            value = getattr(self, name)
            if not 0 <= value <= 1:
                raise ValueError(f"{name} must be a probability in [0, 1], got {value}")
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be positive")


@dataclass(frozen=True)
class Butterfly:
    """A generated butterfly: a symmetric collection of straight line segments.

    The body is centred on ``x = 0``; the drawing is in arbitrary units and is
    scaled to fit when rendered.
    """

    segments: Tuple[Segment, ...]
    seed: Optional[int] = None
    wing_segments: Tuple[Segment, ...] = field(default=(), repr=False, compare=False)
    body_segments: Tuple[Segment, ...] = field(default=(), repr=False, compare=False)
    antenna_segments: Tuple[Segment, ...] = field(default=(), repr=False, compare=False)

    @property
    def points(self) -> List[Point]:
        """All distinct segment endpoints."""
        seen: Dict[Point, None] = {}
        for a, b in self.segments:
            seen.setdefault(a)
            seen.setdefault(b)
        return list(seen)

    def bounds(self) -> Bounds:
        """``(min_x, min_y, max_x, max_y)`` of the drawing."""
        return bounds(p for seg in self.segments for p in seg)

    def to_svg(self, **kwargs) -> str:
        """Render as an SVG string. See :func:`geometric_butterflies.render_svg`."""
        from .render import render_svg

        return render_svg(self, **kwargs)

    def to_png(self, **kwargs):
        """Render as a :class:`PIL.Image.Image`. See :func:`geometric_butterflies.render_png`."""
        from .render import render_png

        return render_png(self, **kwargs)

    def save(self, path, **kwargs) -> None:
        """Save to ``.svg`` or a raster format such as ``.png``."""
        from .render import save

        save(self, path, **kwargs)


# --------------------------------------------------------------------------
# Wing construction
# --------------------------------------------------------------------------


class _Graph:
    """A tiny undirected graph of points used while building a wing."""

    def __init__(self) -> None:
        self.points: List[Point] = []
        self._index: Dict[Point, int] = {}
        self.edges: Set[FrozenSet[int]] = set()

    def add_point(self, p: Point) -> int:
        if p not in self._index:
            self._index[p] = len(self.points)
            self.points.append(p)
        return self._index[p]

    def add_edge(self, a: Point, b: Point) -> None:
        i, j = self.add_point(a), self.add_point(b)
        if i != j:
            self.edges.add(frozenset((i, j)))

    def degree(self, p: Point) -> int:
        i = self._index[p]
        return sum(1 for e in self.edges if i in e)

    def segments(self) -> List[Segment]:
        out = []
        for e in self.edges:
            i, j = sorted(e)
            out.append((self.points[i], self.points[j]))
        return out


def _uniform(rng: random.Random, r: FloatRange) -> float:
    return rng.uniform(r[0], r[1])


def _profile(controls: Sequence[Tuple[float, float]], angle: float) -> float:
    """Piecewise-linear interpolation of a radius profile over angle."""
    if angle <= controls[0][0]:
        return controls[0][1]
    for (a0, r0), (a1, r1) in zip(controls, controls[1:]):
        if a0 <= angle <= a1:
            t = (angle - a0) / (a1 - a0) if a1 != a0 else 0.0
            return r0 + t * (r1 - r0)
    return controls[-1][1]


def _sample_angles(rng: random.Random, start: float, end: float, n_interior: int) -> List[float]:
    """Sorted angles: ``start``, ``n_interior`` stratified samples, ``end``."""
    angles = [start]
    span = (end - start) / (n_interior + 1)
    for k in range(n_interior):
        centre = start + span * (k + 1)
        angles.append(centre + rng.uniform(-0.3, 0.3) * span)
    angles.append(end)
    return angles


def _interp_radius(root: Point, ring: Sequence[Point], angle: float) -> float:
    """Approximate outline radius from ``root`` at ``angle`` (linear by angle)."""
    angs = [angle_from(root, p) for p in ring]
    rads = [((p.x - root.x) ** 2 + (p.y - root.y) ** 2) ** 0.5 for p in ring]
    return _profile(list(zip(angs, rads)), angle)


def _build_wing(
    rng: random.Random,
    root: Point,
    ring: Sequence[Point],
    config: ButterflyConfig,
) -> _Graph:
    """Facet a star-shaped wing polygon ``[root, *ring]`` into a planar graph."""
    g = _Graph()

    # Outline.
    g.add_edge(root, ring[0])
    for a, b in zip(ring, ring[1:]):
        g.add_edge(a, b)
    g.add_edge(ring[-1], root)

    # Interior points, stratified by angle between the first and last vertex.
    first_angle = angle_from(root, ring[0])
    last_angle = angle_from(root, ring[-1])
    k = rng.randint(*config.inner_points)
    inner: List[Point] = []
    span = (last_angle - first_angle) / k
    for i in range(k):
        a = first_angle + span * (i + rng.uniform(0.25, 0.75))
        r = _interp_radius(root, ring, a) * _uniform(rng, config.inner_depth)
        inner.append(polar(root, a, r))

    # Inner layer: fan from the root.
    for p in inner:
        g.add_edge(root, p)

    # Outer strip between chain [ring0, *inner, ringN] and the outline ring.
    chain = [ring[0], *inner, ring[-1]]
    for a, b in zip(chain, chain[1:]):
        g.add_edge(a, b)

    diagonals: List[Tuple[Point, Point]] = []
    i = o = 0
    while i < len(chain) - 1 or o < len(ring) - 1:
        if i == len(chain) - 1:
            o += 1
        elif o == len(ring) - 1:
            i += 1
        elif angle_from(root, chain[i + 1]) < angle_from(root, ring[o + 1]):
            i += 1
        else:
            o += 1
        a, b = chain[i], ring[o]
        if a != b:
            diagonals.append((a, b))

    for a, b in diagonals:
        g.add_edge(a, b)

    # Merge some facets by dropping diagonals, keeping interior points well
    # connected (at least three lines meet at each of them).
    inner_set = set(inner)
    rng.shuffle(diagonals)
    for a, b in diagonals:
        if rng.random() >= config.edge_drop_probability:
            continue
        if any(p in inner_set and g.degree(p) <= 3 for p in (a, b)):
            continue
        edge = frozenset((g.add_point(a), g.add_point(b)))
        if edge in g.edges and not _is_outline(a, b, root, ring, chain):
            g.edges.discard(edge)
    return g


def _is_outline(a: Point, b: Point, root: Point, ring: Sequence[Point], chain: Sequence[Point]) -> bool:
    pairs = {frozenset(p) for p in zip(ring, ring[1:])}
    pairs |= {frozenset(p) for p in zip(chain, chain[1:])}
    pairs |= {frozenset((root, ring[0])), frozenset((root, ring[-1]))}
    return frozenset((a, b)) in pairs


def _forewing_ring(rng: random.Random, root: Point, config: ButterflyConfig) -> List[Point]:
    length = WING_LENGTH
    start = rng.uniform(-74, -58)
    tip = rng.uniform(-48, -30)
    end = rng.uniform(-10, -1)
    controls = [
        (start, rng.uniform(0.5, 0.75)),
        (tip, rng.uniform(0.95, 1.05)),
        (end, rng.uniform(0.45, 0.65)),
    ]
    n = rng.randint(*config.forewing_vertices)
    angles = _sample_angles(rng, start, end, n - 2)
    ring = []
    for i, a in enumerate(angles):
        r = _profile(controls, a)
        if 0 < i < len(angles) - 1:
            r *= 1 + rng.uniform(-config.jitter, config.jitter)
        ring.append(polar(root, a, r * length))
    return ring


def _hindwing_ring(
    rng: random.Random, root: Point, junction: Point, config: ButterflyConfig
) -> List[Point]:
    length = WING_LENGTH * _uniform(rng, config.hindwing_scale)
    start = max(angle_from(root, junction) + 8, rng.uniform(4, 14))
    end = rng.uniform(72, 86)
    controls = [
        (start, rng.uniform(0.85, 1.0)),
        (rng.uniform(30, 55), rng.uniform(0.9, 1.1)),
        (end, rng.uniform(0.5, 0.75)),
    ]
    n = rng.randint(*config.hindwing_vertices)
    angles = _sample_angles(rng, start, end, max(n - 2, 0))
    if n == 1:
        angles = [rng.uniform(start, end)]
    ring = [junction]
    for a in angles:
        r = _profile(controls, a) * (1 + rng.uniform(-config.jitter, config.jitter))
        ring.append(polar(root, a, r * length))
    return ring


def _body(
    rng: random.Random, half_width: float, roots: Sequence[Point]
) -> Tuple[List[Segment], Point]:
    """Elongated hexagonal body; returns its segments and the head tip."""
    root_ys = sorted(r.y for r in roots)
    top_side = root_ys[0] - rng.uniform(1.5, 3.0) * half_width
    head = Point(0.0, top_side - rng.uniform(1.2, 2.2) * half_width)
    bottom_side = root_ys[-1] + rng.uniform(2.5, 5.0) * half_width
    taper = Point(half_width * rng.uniform(0.35, 0.7), bottom_side + rng.uniform(2.5, 5.0) * half_width)
    tail = Point(0.0, taper.y + rng.uniform(1.5, 3.5) * half_width)

    right_side = [Point(half_width, top_side), *sorted(set(roots), key=lambda p: p.y),
                  Point(half_width, bottom_side)]
    outline = [head, *right_side, taper, tail]
    segments: List[Segment] = list(zip(outline, outline[1:]))
    segments += [(a.mirrored(), b.mirrored()) for a, b in segments]
    return segments, head


def _antennae(rng: random.Random, head: Point) -> List[Segment]:
    length = WING_LENGTH * rng.uniform(0.3, 0.45)
    a1 = rng.uniform(-78, -62)
    bend = rng.uniform(-12, 12)
    joint = polar(head, a1, length * rng.uniform(0.45, 0.65))
    tip = polar(joint, a1 + bend, length * rng.uniform(0.35, 0.55))
    right = [(head, joint), (joint, tip)]
    return right + [(a.mirrored(), b.mirrored()) for a, b in right]


def _mirror_pairs(segments: Sequence[Segment]) -> List[Segment]:
    return list(segments) + [(a.mirrored(), b.mirrored()) for a, b in segments]


def _attempt(rng: random.Random, config: ButterflyConfig) -> Optional[Butterfly]:
    half_width = WING_LENGTH * _uniform(rng, config.body_width)
    root_f = Point(half_width, 0.0)
    if rng.random() < config.split_root_probability:
        root_h = Point(half_width, rng.uniform(1.0, 3.0) * half_width)
    else:
        root_h = root_f

    fore_ring = _forewing_ring(rng, root_f, config)
    hind_ring = _hindwing_ring(rng, root_h, fore_ring[-1], config)

    fore = _build_wing(rng, root_f, fore_ring, config)
    hind = _build_wing(rng, root_h, hind_ring, config)

    right_wing = fore.segments() + hind.segments()
    # Everything on the right wing must stay right of the body edge.
    if any(p.x < half_width - 1e-9 for seg in right_wing for p in seg):
        return None
    if not is_planar(right_wing):
        return None

    body, head = _body(rng, half_width, [root_f, root_h])
    wing_segments = _mirror_pairs(right_wing)
    segments = wing_segments + body
    if not is_planar(segments):
        return None

    antenna: List[Segment] = []
    if rng.random() < config.antennae_probability:
        for _ in range(10):
            candidate = _antennae(rng, head)
            if not any(segments_cross(a, s) for a in candidate for s in segments):
                antenna = candidate
                break

    return Butterfly(
        segments=tuple(segments + antenna),
        wing_segments=tuple(wing_segments),
        body_segments=tuple(body),
        antenna_segments=tuple(antenna),
    )


def generate_butterfly(
    seed: Optional[int] = None, config: Optional[ButterflyConfig] = None
) -> Butterfly:
    """Generate a single random geometric butterfly.

    Parameters
    ----------
    seed:
        Seed for the random number generator. The same seed and config
        always produce the same butterfly. ``None`` picks a random seed,
        which is recorded on the returned :class:`Butterfly`.
    config:
        Optional :class:`ButterflyConfig` controlling the style.
    """
    config = config or ButterflyConfig()
    if seed is None:
        seed = random.SystemRandom().randrange(2**32)
    rng = random.Random(seed)
    for _ in range(config.max_attempts):
        butterfly = _attempt(rng, config)
        if butterfly is not None:
            return Butterfly(
                segments=butterfly.segments,
                seed=seed,
                wing_segments=butterfly.wing_segments,
                body_segments=butterfly.body_segments,
                antenna_segments=butterfly.antenna_segments,
            )
    raise RuntimeError(
        f"Could not generate a valid butterfly in {config.max_attempts} attempts "
        f"(seed={seed}); try a less extreme configuration."
    )


def generate_butterflies(
    count: int, seed: Optional[int] = None, config: Optional[ButterflyConfig] = None
) -> List[Butterfly]:
    """Generate ``count`` butterflies; reproducible when ``seed`` is given."""
    if count < 0:
        raise ValueError("count must be non-negative")
    master = random.Random(seed) if seed is not None else random.SystemRandom()
    return [generate_butterfly(master.randrange(2**32), config) for _ in range(count)]
