"""Tiny dependency-free SVG path parser.

Replaces the parts of ``svgpathtools`` we actually use (``parse_path``,
``Line``, ``CubicBezier``, ``QuadraticBezier``, ``Arc``, ``Path``) so the
frozen .exe doesn't need to bundle numpy/scipy.

fontTools' :class:`SVGPathPen` only emits ``M``, ``L``, ``Q``, ``C``, ``Z``
(fonts have no arcs), so only those commands need to round-trip
byte-identically with the original bot output. ``Arc`` is kept as a stub
for ``isinstance`` checks in the downstream pipeline.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterator, List


@dataclass
class Line:
    start: complex
    end: complex


@dataclass
class CubicBezier:
    start: complex
    control1: complex
    control2: complex
    end: complex


@dataclass
class QuadraticBezier:
    start: complex
    control: complex
    end: complex


@dataclass
class Arc:
    start: complex
    radius: complex
    rotation: float
    large_arc: bool
    sweep: bool
    end: complex

    def as_cubic_curves(self) -> List[CubicBezier]:
        # fontTools never emits arcs, so this path is dead code in our
        # pipeline, but keep a safe fallback (straight line) to avoid
        # hard failures on pathological inputs.
        return [CubicBezier(self.start, self.start, self.end, self.end)]


Segment = object  # Union[Line, CubicBezier, QuadraticBezier, Arc]


class Path:
    """A minimal stand-in for svgpathtools.Path."""

    def __init__(self, segments: List[Segment] | None = None) -> None:
        self._segments: List[Segment] = list(segments or [])
        # Track where each subpath starts so continuous_subpaths() can slice.
        # Populated by parse_path.
        self._subpath_breaks: List[int] = []

    def __iter__(self) -> Iterator[Segment]:
        return iter(self._segments)

    def __len__(self) -> int:
        return len(self._segments)

    def __getitem__(self, index: int) -> Segment:
        return self._segments[index]

    def translated(self, offset: complex) -> "Path":
        translated_segments: List[Segment] = []
        for seg in self._segments:
            if isinstance(seg, Line):
                translated_segments.append(Line(seg.start + offset, seg.end + offset))
            elif isinstance(seg, CubicBezier):
                translated_segments.append(
                    CubicBezier(
                        seg.start + offset,
                        seg.control1 + offset,
                        seg.control2 + offset,
                        seg.end + offset,
                    )
                )
            elif isinstance(seg, QuadraticBezier):
                translated_segments.append(
                    QuadraticBezier(seg.start + offset, seg.control + offset, seg.end + offset)
                )
            elif isinstance(seg, Arc):
                translated_segments.append(
                    Arc(
                        seg.start + offset,
                        seg.radius,
                        seg.rotation,
                        seg.large_arc,
                        seg.sweep,
                        seg.end + offset,
                    )
                )
            else:  # pragma: no cover - defensive
                translated_segments.append(seg)
        new_path = Path(translated_segments)
        new_path._subpath_breaks = list(self._subpath_breaks)
        return new_path

    def continuous_subpaths(self) -> List["Path"]:
        if not self._segments:
            return []
        breaks = list(self._subpath_breaks) or [0]
        if breaks[0] != 0:
            breaks = [0] + breaks
        breaks.append(len(self._segments))
        sub_paths: List[Path] = []
        for start, end in zip(breaks, breaks[1:]):
            if end <= start:
                continue
            sub = Path(self._segments[start:end])
            sub_paths.append(sub)
        return sub_paths

    def bbox(self) -> tuple[float, float, float, float]:
        # Returns (xmin, xmax, ymin, ymax) to match svgpathtools' bbox order.
        xs: List[float] = []
        ys: List[float] = []
        for seg in self._segments:
            if isinstance(seg, Line):
                points = [seg.start, seg.end]
            elif isinstance(seg, CubicBezier):
                points = [seg.start, seg.control1, seg.control2, seg.end]
            elif isinstance(seg, QuadraticBezier):
                points = [seg.start, seg.control, seg.end]
            elif isinstance(seg, Arc):
                points = [seg.start, seg.end]
            else:
                points = []
            for p in points:
                xs.append(p.real)
                ys.append(p.imag)
        if not xs:
            return (0.0, 0.0, 0.0, 0.0)
        return (min(xs), max(xs), min(ys), max(ys))


_TOKEN_RE = re.compile(r"([MmLlHhVvCcSsQqTtAaZz])|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)")


def _tokenize(d: str) -> List[str]:
    tokens: List[str] = []
    for match in _TOKEN_RE.finditer(d):
        tokens.append(match.group(0))
    return tokens


def parse_path(d: str) -> Path:
    """Parse an SVG path string (fontTools output subset).

    Supported commands: M/m, L/l, H/h, V/v, C/c, S/s, Q/q, T/t, A/a, Z/z.
    """
    tokens = _tokenize(d)
    segments: List[Segment] = []
    subpath_breaks: List[int] = []

    i = 0
    current = 0j
    subpath_start = 0j
    last_control2: complex | None = None  # for S command smoothing
    last_quad_control: complex | None = None  # for T command smoothing
    last_command: str = ""

    def _num() -> float:
        nonlocal i
        value = float(tokens[i])
        i += 1
        return value

    def _point_abs() -> complex:
        return complex(_num(), _num())

    while i < len(tokens):
        token = tokens[i]
        if not token:
            i += 1
            continue
        if token.isalpha():
            cmd = token
            i += 1
        else:
            # Implicit repeat of previous command — if M/m, next pairs are L/l.
            if last_command in ("M", "m"):
                cmd = "L" if last_command == "M" else "l"
            else:
                cmd = last_command or "M"

        relative = cmd.islower()
        letter = cmd.upper()

        if letter == "M":
            point = _point_abs()
            if relative:
                point = current + point
            current = point
            subpath_start = point
            subpath_breaks.append(len(segments))
            last_control2 = None
            last_quad_control = None
        elif letter == "Z":
            if current != subpath_start:
                segments.append(Line(current, subpath_start))
            current = subpath_start
            last_control2 = None
            last_quad_control = None
        elif letter == "L":
            point = _point_abs()
            if relative:
                point = current + point
            segments.append(Line(current, point))
            current = point
            last_control2 = None
            last_quad_control = None
        elif letter == "H":
            x = _num()
            point = complex(current.real + x if relative else x, current.imag)
            segments.append(Line(current, point))
            current = point
            last_control2 = None
            last_quad_control = None
        elif letter == "V":
            y = _num()
            point = complex(current.real, current.imag + y if relative else y)
            segments.append(Line(current, point))
            current = point
            last_control2 = None
            last_quad_control = None
        elif letter == "C":
            c1 = _point_abs()
            c2 = _point_abs()
            end = _point_abs()
            if relative:
                c1 = current + c1
                c2 = current + c2
                end = current + end
            segments.append(CubicBezier(current, c1, c2, end))
            current = end
            last_control2 = c2
            last_quad_control = None
        elif letter == "S":
            c2 = _point_abs()
            end = _point_abs()
            if relative:
                c2 = current + c2
                end = current + end
            c1 = 2 * current - last_control2 if last_control2 is not None else current
            segments.append(CubicBezier(current, c1, c2, end))
            current = end
            last_control2 = c2
            last_quad_control = None
        elif letter == "Q":
            c = _point_abs()
            end = _point_abs()
            if relative:
                c = current + c
                end = current + end
            segments.append(QuadraticBezier(current, c, end))
            current = end
            last_quad_control = c
            last_control2 = None
        elif letter == "T":
            end = _point_abs()
            if relative:
                end = current + end
            c = 2 * current - last_quad_control if last_quad_control is not None else current
            segments.append(QuadraticBezier(current, c, end))
            current = end
            last_quad_control = c
            last_control2 = None
        elif letter == "A":
            rx = _num()
            ry = _num()
            rotation = _num()
            large_arc = bool(int(float(_num())))
            sweep = bool(int(float(_num())))
            end = _point_abs()
            if relative:
                end = current + end
            segments.append(Arc(current, complex(rx, ry), rotation, large_arc, sweep, end))
            current = end
            last_control2 = None
            last_quad_control = None
        else:  # pragma: no cover - unknown command
            raise ValueError(f"Unsupported SVG path command: {cmd}")

        last_command = cmd

    path = Path(segments)
    path._subpath_breaks = subpath_breaks
    return path
