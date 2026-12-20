"""Pure-Python immutable 3D geometry kernel and Wavefront .obj exporter.

Coordinate convention: right-handed, Y-up.
Face winding: strict outward counter-clockwise (CCW).
Indices inside MeshPart are 0-based; OBJ export converts them to 1-based.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

Vec3 = tuple[float, float, float]
Face = tuple[int, ...]


@dataclass(frozen=True)
class MeshPart:
    """A single named mesh object with optional sRGB base color (0..1) and image material."""

    name: str
    vertices: tuple[Vec3, ...]
    faces: tuple[Face, ...]
    color: Vec3 | None = None
    material: str | None = None
    material_scale: tuple[float, float] = (1.0, 1.0)


@dataclass(frozen=True)
class CloneSpec:
    """Preserves cloning recipe so `count(...)` and `area(...)` compose in any order."""

    source: Mesh
    count: int = 1
    area: str = "expand"
    options: tuple[tuple[str, Any], ...] = ()


@dataclass(frozen=True)
class Mesh:
    """Immutable collection of named mesh parts (a 3D node or scene)."""

    parts: tuple[MeshPart, ...]
    clone_spec: CloneSpec | None = None

    @property
    def part_count(self) -> int:
        return len(self.parts)

    @property
    def vertex_count(self) -> int:
        return sum(len(p.vertices) for p in self.parts)

    @property
    def face_count(self) -> int:
        return sum(len(p.faces) for p in self.parts)

    def bounds(self) -> tuple[Vec3, Vec3]:
        """Return axis-aligned bounding box (min_vec, max_vec)."""
        xs: list[float] = []
        ys: list[float] = []
        zs: list[float] = []
        for part in self.parts:
            for x, y, z in part.vertices:
                xs.append(x)
                ys.append(y)
                zs.append(z)
        if not xs:
            return ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
        return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))

    def size(self) -> Vec3:
        """Return axis-aligned bounding box dimensions (width, height, depth)."""
        mn, mx = self.bounds()
        return (mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2])


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------

def make_cube(
    width: float = 1.0,
    height: float = 1.0,
    depth: float = 1.0,
    name: str = "cube",
) -> Mesh:
    """Create a box centered at the origin with outward CCW quads."""
    if width <= 0 or height <= 0 or depth <= 0:
        raise ValueError("cube dimensions must be greater than 0")
    hx = width / 2.0
    hy = height / 2.0
    hz = depth / 2.0
    vertices: tuple[Vec3, ...] = (
        (-hx, -hy, -hz),  # 0
        (hx, -hy, -hz),   # 1
        (hx, hy, -hz),    # 2
        (-hx, hy, -hz),   # 3
        (-hx, -hy, hz),   # 4
        (hx, -hy, hz),    # 5
        (hx, hy, hz),     # 6
        (-hx, hy, hz),    # 7
    )
    faces: tuple[Face, ...] = (
        (4, 5, 6, 7),  # +Z front
        (1, 0, 3, 2),  # -Z back
        (5, 1, 2, 6),  # +X right
        (0, 4, 7, 3),  # -X left
        (7, 6, 2, 3),  # +Y top
        (0, 1, 5, 4),  # -Y bottom
    )
    return Mesh((MeshPart(name=name, vertices=vertices, faces=faces),))


def make_sphere(
    radius: float = 1.0,
    segments: int = 16,
    rings: int = 12,
    name: str = "sphere",
) -> Mesh:
    """Create a UV sphere centered at the origin with outward CCW winding."""
    if radius <= 0:
        raise ValueError("sphere radius must be greater than 0")
    if segments < 3:
        raise ValueError("sphere segments must be at least 3")
    if rings < 2:
        raise ValueError("sphere rings must be at least 2")

    vertices: list[Vec3] = [(0.0, float(radius), 0.0)]  # index 0: north pole

    for j in range(1, rings):
        phi = math.pi * j / rings
        y = radius * math.cos(phi)
        ring_r = radius * math.sin(phi)
        for i in range(segments):
            theta = 2.0 * math.pi * i / segments
            x = ring_r * math.cos(theta)
            z = -ring_r * math.sin(theta)
            vertices.append((x, y, z))

    south_idx = len(vertices)
    vertices.append((0.0, -float(radius), 0.0))

    faces: list[Face] = []
    # Top cap triangles
    for i in range(segments):
        nxt = (i + 1) % segments
        faces.append((0, 1 + i, 1 + nxt))

    # Middle bands (quads)
    for j in range(rings - 2):
        upper_start = 1 + j * segments
        lower_start = upper_start + segments
        for i in range(segments):
            nxt = (i + 1) % segments
            a = upper_start + i
            b = upper_start + nxt
            c = lower_start + i
            d = lower_start + nxt
            faces.append((a, c, d, b))

    # Bottom cap triangles
    last_start = 1 + (rings - 2) * segments
    for i in range(segments):
        nxt = (i + 1) % segments
        faces.append((south_idx, last_start + nxt, last_start + i))

    return Mesh((MeshPart(name=name, vertices=tuple(vertices), faces=tuple(faces)),))


def make_cylinder(
    radius: float = 1.0,
    height: float = 2.0,
    segments: int = 24,
    radius_top: float | None = None,
    name: str = "cylinder",
) -> Mesh:
    """Create a cylinder, frustum, or cone centered at the origin."""
    r_bot = float(radius)
    r_top = r_bot if radius_top is None else float(radius_top)

    if height <= 0:
        raise ValueError("cylinder height must be greater than 0")
    if segments < 3:
        raise ValueError("cylinder segments must be at least 3")
    if r_bot < 0 or r_top < 0:
        raise ValueError("cylinder radii cannot be negative")
    if r_bot == 0 and r_top == 0:
        raise ValueError("cylinder requires at least one radius greater than 0")

    hy = height / 2.0
    vertices: list[Vec3] = []
    faces: list[Face] = []

    if r_top == 0:
        # Upward-pointing cone
        for i in range(segments):
            theta = 2.0 * math.pi * i / segments
            vertices.append((r_bot * math.cos(theta), -hy, -r_bot * math.sin(theta)))
        apex_idx = len(vertices)
        vertices.append((0.0, hy, 0.0))
        bot_center_idx = len(vertices)
        vertices.append((0.0, -hy, 0.0))

        for i in range(segments):
            nxt = (i + 1) % segments
            faces.append((i, nxt, apex_idx))
            faces.append((bot_center_idx, nxt, i))

    elif r_bot == 0:
        # Downward-pointing cone
        for i in range(segments):
            theta = 2.0 * math.pi * i / segments
            vertices.append((r_top * math.cos(theta), hy, -r_top * math.sin(theta)))
        apex_idx = len(vertices)
        vertices.append((0.0, -hy, 0.0))
        top_center_idx = len(vertices)
        vertices.append((0.0, hy, 0.0))

        for i in range(segments):
            nxt = (i + 1) % segments
            faces.append((apex_idx, nxt, i))
            faces.append((top_center_idx, i, nxt))

    else:
        # Full cylinder or frustum
        bot_start = 0
        for i in range(segments):
            theta = 2.0 * math.pi * i / segments
            vertices.append((r_bot * math.cos(theta), -hy, -r_bot * math.sin(theta)))

        top_start = len(vertices)
        for i in range(segments):
            theta = 2.0 * math.pi * i / segments
            vertices.append((r_top * math.cos(theta), hy, -r_top * math.sin(theta)))

        bot_center_idx = len(vertices)
        vertices.append((0.0, -hy, 0.0))
        top_center_idx = len(vertices)
        vertices.append((0.0, hy, 0.0))

        for i in range(segments):
            nxt = (i + 1) % segments
            b0 = bot_start + i
            b1 = bot_start + nxt
            t0 = top_start + i
            t1 = top_start + nxt
            faces.append((b0, b1, t1, t0))
            faces.append((top_center_idx, t0, t1))
            faces.append((bot_center_idx, b1, b0))

    return Mesh((MeshPart(name=name, vertices=tuple(vertices), faces=tuple(faces)),))


def make_cone(
    radius: float = 1.0,
    height: float = 2.0,
    segments: int = 24,
    name: str = "cone",
) -> Mesh:
    """Create a cone centered at the origin."""
    return make_cylinder(radius=radius, height=height, segments=segments, radius_top=0.0, name=name)


def make_pyramid(
    base: float = 1.0,
    height: float = 1.0,
    sides: int = 4,
    name: str = "pyramid",
) -> Mesh:
    """Create an n-sided pyramid centered at the origin.

    For sides=4, the base is an axis-aligned square of exact side length `base`.
    """
    if base <= 0:
        raise ValueError("pyramid base must be greater than 0")
    if height <= 0:
        raise ValueError("pyramid height must be greater than 0")
    if sides < 3:
        raise ValueError("pyramid sides must be at least 3")

    hy = height / 2.0
    circumradius = base / (2.0 * math.sin(math.pi / sides))
    angle_offset = math.pi / sides

    vertices: list[Vec3] = []
    for i in range(sides):
        theta = angle_offset + 2.0 * math.pi * i / sides
        x = circumradius * math.cos(theta)
        z = -circumradius * math.sin(theta)
        vertices.append((x, -hy, z))

    apex_idx = len(vertices)
    vertices.append((0.0, hy, 0.0))

    faces: list[Face] = []
    for i in range(sides):
        nxt = (i + 1) % sides
        faces.append((i, nxt, apex_idx))

    # Base face facing -Y
    faces.append(tuple(range(sides - 1, -1, -1)))

    return Mesh((MeshPart(name=name, vertices=tuple(vertices), faces=tuple(faces)),))


def make_plane(
    width: float = 1.0,
    depth: float = 1.0,
    subdivisions: int = 1,
    name: str = "plane",
) -> Mesh:
    """Create a horizontal XZ plane at y = 0 facing +Y."""
    if width <= 0 or depth <= 0:
        raise ValueError("plane dimensions must be greater than 0")
    if subdivisions < 1:
        raise ValueError("plane subdivisions must be at least 1")

    hx = width / 2.0
    hz = depth / 2.0
    stride = subdivisions + 1

    vertices: list[Vec3] = []
    for iz in range(stride):
        z = -hz + depth * (iz / subdivisions)
        for ix in range(stride):
            x = -hx + width * (ix / subdivisions)
            vertices.append((x, 0.0, z))

    faces: list[Face] = []
    for iz in range(subdivisions):
        for ix in range(subdivisions):
            v00 = iz * stride + ix
            v10 = v00 + 1
            v01 = (iz + 1) * stride + ix
            v11 = v01 + 1
            faces.append((v00, v01, v11, v10))

    return Mesh((MeshPart(name=name, vertices=tuple(vertices), faces=tuple(faces)),))


# ---------------------------------------------------------------------------
# Pure transformations & composition
# ---------------------------------------------------------------------------

NAMED_COLORS: dict[str, str] = {
    "black": "#1B1B1B",
    "white": "#F8FAFC",
    "gray": "#94A3B8",
    "grey": "#94A3B8",
    "red": "#EF4444",
    "green": "#22C55E",
    "blue": "#0D69AC",
    "yellow": "#F5CD30",
    "orange": "#F97316",
    "purple": "#A855F7",
    "cyan": "#06B6D4",
    "brown": "#92400E",
    "pink": "#EC4899",
}


def parse_color(value: str | tuple[float, float, float]) -> Vec3:
    """Parse a hex string ('#RGB'/'#RRGGBB'), named color, or RGB tuple into sRGB floats [0, 1]."""
    if isinstance(value, str):
        raw = value.strip().lower()
        if raw in NAMED_COLORS:
            raw = NAMED_COLORS[raw].lower()
        if raw.startswith("#"):
            hex_str = raw[1:]
        else:
            raise ValueError(f"Unknown color '{value}' (use '#RRGGBB', '#RGB', or a named color)")
        if len(hex_str) == 3:
            hex_str = "".join(ch * 2 for ch in hex_str)
        if len(hex_str) != 6:
            raise ValueError(f"Invalid hex color '{value}' (expected '#RGB' or '#RRGGBB')")
        try:
            r = int(hex_str[0:2], 16) / 255.0
            g = int(hex_str[2:4], 16) / 255.0
            b = int(hex_str[4:6], 16) / 255.0
        except ValueError as exc:
            raise ValueError(f"Invalid hex color '{value}'") from exc
        return (r, g, b)

    r, g, b = float(value[0]), float(value[1]), float(value[2])
    if r < 0.0 or g < 0.0 or b < 0.0:
        raise ValueError("RGB color values cannot be negative")
    if r > 1.0 or g > 1.0 or b > 1.0:
        if r > 255.0 or g > 255.0 or b > 255.0:
            raise ValueError("RGB color values must be in 0..1 or 0..255")
        r, g, b = r / 255.0, g / 255.0, b / 255.0
    return (r, g, b)


def color_mesh(mesh: Mesh, rgb: Vec3) -> Mesh:
    """Return a new Mesh with the given sRGB base color applied to all parts."""
    clean = (float(rgb[0]), float(rgb[1]), float(rgb[2]))
    return Mesh(tuple(
        MeshPart(
            name=p.name,
            vertices=p.vertices,
            faces=p.faces,
            color=clean,
            material=p.material,
            material_scale=p.material_scale,
        )
        for p in mesh.parts
    ))


def material_mesh(
    mesh: Mesh,
    texture_path: str,
    repeat_x: float = 1.0,
    repeat_y: float = 1.0,
) -> Mesh:
    """Return a new Mesh with an image-based texture material applied to all parts."""
    rx = float(repeat_x)
    ry = float(repeat_y)
    if rx <= 0.0 or ry <= 0.0:
        raise ValueError("material scale/repeat values must be greater than 0")
    clean_path = str(texture_path).strip()
    if not clean_path:
        raise ValueError("material() path cannot be empty")
    return Mesh(tuple(
        MeshPart(
            name=p.name,
            vertices=p.vertices,
            faces=p.faces,
            color=p.color,
            material=clean_path,
            material_scale=(rx, ry),
        )
        for p in mesh.parts
    ))


def part_bounds(part: MeshPart) -> tuple[Vec3, Vec3]:
    """Return axis-aligned bounding box (min_vec, max_vec) for a single MeshPart."""
    if not part.vertices:
        return ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    xs = [v[0] for v in part.vertices]
    ys = [v[1] for v in part.vertices]
    zs = [v[2] for v in part.vertices]
    return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


def compute_triangle_uvs(
    part: MeshPart,
    v0: Vec3,
    v1: Vec3,
    v2: Vec3,
    normal: Vec3,
    bounds: tuple[Vec3, Vec3] | None = None,
) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    """Compute box/triplanar UV coordinates for a triangle normalized to the part AABB."""
    mn, mx = bounds if bounds is not None else part_bounds(part)
    w = max(mx[0] - mn[0], 1e-6)
    h = max(mx[1] - mn[1], 1e-6)
    d = max(mx[2] - mn[2], 1e-6)
    sx, sy = part.material_scale
    ax, ay, az = abs(normal[0]), abs(normal[1]), abs(normal[2])

    def _proj(v: Vec3) -> tuple[float, float]:
        if ax >= ay and ax >= az:
            u = (v[2] - mn[2]) / d
            tv = (v[1] - mn[1]) / h
        elif ay >= ax and ay >= az:
            u = (v[0] - mn[0]) / w
            tv = (v[2] - mn[2]) / d
        else:
            u = (v[0] - mn[0]) / w
            tv = (v[1] - mn[1]) / h
        return (u * sx, tv * sy)

    return (_proj(v0), _proj(v1), _proj(v2))


def transform_move(mesh: Mesh, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> Mesh:
    dx, dy, dz = float(x), float(y), float(z)
    parts = tuple(
        MeshPart(
            name=p.name,
            vertices=tuple((vx + dx, vy + dy, vz + dz) for vx, vy, vz in p.vertices),
            faces=p.faces,
            color=p.color,
            material=p.material,
            material_scale=p.material_scale,
        )
        for p in mesh.parts
    )
    return Mesh(parts)


def transform_rotate(
    mesh: Mesh,
    rx_deg: float = 0.0,
    ry_deg: float = 0.0,
    rz_deg: float = 0.0,
) -> Mesh:
    """Rotate mesh around X, then Y, then Z axes (angles in degrees)."""
    rx = math.radians(rx_deg)
    ry = math.radians(ry_deg)
    rz = math.radians(rz_deg)

    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    def _rot(v: Vec3) -> Vec3:
        x, y, z = v
        # Rx
        y1 = y * cx - z * sx
        z1 = y * sx + z * cx
        x1 = x
        # Ry
        x2 = x1 * cy + z1 * sy
        z2 = -x1 * sy + z1 * cy
        y2 = y1
        # Rz
        x3 = x2 * cz - y2 * sz
        y3 = x2 * sz + y2 * cz
        z3 = z2
        return (x3, y3, z3)

    parts = tuple(
        MeshPart(
            name=p.name,
            vertices=tuple(_rot(v) for v in p.vertices),
            faces=p.faces,
            color=p.color,
            material=p.material,
            material_scale=p.material_scale,
        )
        for p in mesh.parts
    )
    return Mesh(parts)


def transform_scale(mesh: Mesh, sx: float = 1.0, sy: float = 1.0, sz: float = 1.0) -> Mesh:
    """Scale mesh along X, Y, Z. Reverses face winding if mirrored (det < 0)."""
    fx, fy, fz = float(sx), float(sy), float(sz)
    flip = (fx * fy * fz) < 0.0
    parts = tuple(
        MeshPart(
            name=p.name,
            vertices=tuple((vx * fx, vy * fy, vz * fz) for vx, vy, vz in p.vertices),
            faces=tuple(tuple(reversed(f)) for f in p.faces) if flip else p.faces,
            color=p.color,
            material=p.material,
            material_scale=p.material_scale,
        )
        for p in mesh.parts
    )
    return Mesh(parts)


def rename_mesh(mesh: Mesh, label: str) -> Mesh:
    """Rename a single-part mesh or prefix all parts in a multi-part mesh."""
    clean = str(label).strip() or "object"
    if len(mesh.parts) == 1:
        p = mesh.parts[0]
        return Mesh((MeshPart(
            name=clean,
            vertices=p.vertices,
            faces=p.faces,
            color=p.color,
            material=p.material,
            material_scale=p.material_scale,
        ),))
    parts = tuple(
        MeshPart(
            name=f"{clean}_{i}",
            vertices=p.vertices,
            faces=p.faces,
            color=p.color,
            material=p.material,
            material_scale=p.material_scale,
        )
        for i, p in enumerate(mesh.parts, start=1)
    )
    return Mesh(parts)


def merge_meshes(items: Iterable[Mesh]) -> Mesh:
    """Combine multiple Meshes into a single Mesh preserving each part."""
    parts: list[MeshPart] = []
    for item in items:
        parts.extend(item.parts)
    return Mesh(tuple(parts))


# ---------------------------------------------------------------------------
# Wavefront .obj exporter
# ---------------------------------------------------------------------------

def _fmt_coord(value: float) -> str:
    v = round(float(value), 6)
    if v == 0.0:
        v = 0.0  # eliminate -0.0
    return f"{v:.6g}" if abs(v) >= 1e5 or (0 < abs(v) < 1e-4) else str(v)


def _sanitize_obj_name(name: str) -> str:
    sanitized = "_".join(name.strip().split())
    return sanitized or "object"


def to_obj(mesh: Mesh) -> str:
    """Serialize a Mesh to Wavefront .obj text."""
    lines: list[str] = ["# Generated by NodeLang"]
    offset = 1  # OBJ vertex indices are 1-based

    for part in mesh.parts:
        lines.append(f"o {_sanitize_obj_name(part.name)}")
        for x, y, z in part.vertices:
            lines.append(f"v {_fmt_coord(x)} {_fmt_coord(y)} {_fmt_coord(z)}")
        for face in part.faces:
            indices = " ".join(str(idx + offset) for idx in face)
            lines.append(f"f {indices}")
        offset += len(part.vertices)

    return "\n".join(lines) + "\n"


def export_obj(mesh: Mesh, filepath: str | Path) -> Path:
    """Write a Mesh as a Wavefront .obj file, creating parent directories if needed."""
    path = Path(filepath)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_obj(mesh), encoding="utf-8", newline="\n")
    return path
