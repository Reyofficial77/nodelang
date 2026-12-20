"""Non-overlapping object cloning and area layout engine for NodeLang."""

from __future__ import annotations

import math
import random
from typing import Any

from .geometry import CloneSpec, Mesh, MeshPart, transform_move, transform_rotate

AREA_TYPES: tuple[str, ...] = (
    "expand",
    "grid",
    "line",
    "stack",
    "wall",
    "circle",
    "spiral",
    "hex",
    "scatter",
    "terrain",
    "cube_grid",
)

AREA_DESCRIPTIONS: dict[str, str] = {
    "expand": "Outward spiral flood fill on XZ (flush like spreading dirt blocks)",
    "grid": "Centered rectangular XZ grid (cols, gap)",
    "line": "Centered straight line along axis 'x', 'y', or 'z' (axis, gap)",
    "stack": "Vertical tower stacked along +Y (gap)",
    "wall": "Vertical XY wall with optional brick stagger (cols, stagger, gap)",
    "circle": "Evenly spaced XZ circle with guaranteed non-overlapping radius (radius, face_center, gap)",
    "spiral": "Outward Archimedean spiral on XZ without overlap (gap)",
    "hex": "Hexagonal close-packed axial rings on XZ (gap)",
    "scatter": "Deterministic random non-overlapping XZ scatter (seed, radius, gap)",
    "terrain": "Spreading XZ blocks with organic Minecraft-style height layers (seed, layers, gap)",
    "cube_grid": "3D cubic lattice (cols, layers, gap)",
}


def _square_spiral_coords(count: int) -> list[tuple[int, int]]:
    """Generate outward integer (gx, gz) grid coords starting at (0, 0)."""
    coords: list[tuple[int, int]] = []
    if count <= 0:
        return coords
    x = z = 0
    coords.append((0, 0))
    step = 1
    while len(coords) < count:
        for _ in range(step):
            if len(coords) >= count:
                break
            x += 1
            coords.append((x, z))
        for _ in range(step):
            if len(coords) >= count:
                break
            z += 1
            coords.append((x, z))
        step += 1
        for _ in range(step):
            if len(coords) >= count:
                break
            x -= 1
            coords.append((x, z))
        for _ in range(step):
            if len(coords) >= count:
                break
            z -= 1
            coords.append((x, z))
        step += 1
    return coords


def _hex_ring_coords(count: int) -> list[tuple[int, int]]:
    """Generate outward hexagonal axial (q, r) coordinates starting at (0, 0)."""
    if count <= 0:
        return []
    coords: list[tuple[int, int]] = [(0, 0)]
    # Start at axial (ring, 0) and walk the 6 hex edges in order
    dirs = ((-1, 1), (-1, 0), (0, -1), (1, -1), (1, 0), (0, 1))
    ring = 1
    while len(coords) < count:
        q = ring
        r = 0
        for dq, dr in dirs:
            for _ in range(ring):
                if len(coords) >= count:
                    return coords
                coords.append((q, r))
                q += dq
                r += dr
        ring += 1
    return coords


def _compute_offsets(
    count: int,
    area: str,
    bw: float,
    bh: float,
    bd: float,
    opts: dict[str, Any],
) -> list[tuple[float, float, float, float]]:
    """Return list of (dx, dy, dz, rot_y_deg) guaranteed free of AABB overlap."""
    gap = max(0.0, float(opts.get("gap", 0.0)))
    sx = bw + gap
    sy = bh + gap
    sz = bd + gap
    diag_xz = math.hypot(bw, bd) + gap
    # Small safety epsilon prevents float-rounding edge touches from failing strict tests
    eps = 1e-4

    if area == "expand":
        return [(gx * sx, 0.0, gz * sz, 0.0) for gx, gz in _square_spiral_coords(count)]

    if area == "grid":
        cols = int(opts.get("cols") or max(1, math.ceil(math.sqrt(count))))
        cols = max(1, cols)
        rows = math.ceil(count / cols)
        x0 = -((cols - 1) * sx) / 2.0
        z0 = -((rows - 1) * sz) / 2.0
        out: list[tuple[float, float, float, float]] = []
        for i in range(count):
            c = i % cols
            r = i // cols
            out.append((x0 + c * sx, 0.0, z0 + r * sz, 0.0))
        return out

    if area == "line":
        axis = str(opts.get("axis", "x")).strip().lower()
        if axis not in ("x", "y", "z"):
            raise ValueError(f"area(line) axis must be 'x', 'y', or 'z', got '{axis}'")
        out = []
        for i in range(count):
            offset = (i - (count - 1) / 2.0)
            if axis == "x":
                out.append((offset * sx, 0.0, 0.0, 0.0))
            elif axis == "y":
                out.append((0.0, i * sy, 0.0, 0.0))
            else:
                out.append((0.0, 0.0, offset * sz, 0.0))
        return out

    if area == "stack":
        return [(0.0, i * sy, 0.0, 0.0) for i in range(count)]

    if area == "wall":
        cols = int(opts.get("cols") or max(1, math.ceil(math.sqrt(count))))
        cols = max(1, cols)
        stagger = bool(opts.get("stagger", False))
        x0 = -((cols - 1) * sx) / 2.0
        out = []
        for i in range(count):
            c = i % cols
            r = i // cols
            brick_shift = (sx * 0.5) if (stagger and r % 2 == 1) else 0.0
            out.append((x0 + c * sx + brick_shift, r * sy, 0.0, 0.0))
        return out

    if area == "circle":
        if count == 1:
            return [(0.0, 0.0, 0.0, 0.0)]
        # Guarantee chord distance >= diag_xz so rotated AABBs never overlap
        min_radius = (diag_xz + eps) / (2.0 * math.sin(math.pi / count))
        req_radius = float(opts["radius"]) if "radius" in opts and opts["radius"] is not None else 0.0
        radius = max(req_radius, min_radius)
        face_center = bool(opts.get("face_center", False))
        out = []
        for i in range(count):
            theta = (2.0 * math.pi * i) / count
            dx = radius * math.cos(theta)
            dz = radius * math.sin(theta)
            rot_y = math.degrees(math.atan2(-dx, -dz)) if face_center else 0.0
            out.append((dx, 0.0, dz, rot_y))
        return out

    if area == "spiral":
        if count == 1:
            return [(0.0, 0.0, 0.0, 0.0)]
        spacing = max(bw, bd) + gap + eps
        # Place along Fermat/golden-angle spiral with collision-checked radial expansion
        golden = math.pi * (3.0 - math.sqrt(5.0))
        placed: list[tuple[float, float]] = [(0.0, 0.0)]
        out = [(0.0, 0.0, 0.0, 0.0)]
        step_idx = 1
        while len(out) < count:
            r = spacing * math.sqrt(step_idx) * 0.9
            theta = step_idx * golden
            dx = r * math.cos(theta)
            dz = r * math.sin(theta)
            # Push outward if AABB collides with any previously placed clone
            while any(abs(dx - px) < sx and abs(dz - pz) < sz for px, pz in placed):
                r += spacing * 0.25
                dx = r * math.cos(theta)
                dz = r * math.sin(theta)
            placed.append((dx, dz))
            out.append((dx, 0.0, dz, 0.0))
            step_idx += 1
        return out

    if area == "hex":
        # Non-overlapping step on XZ accounting for full rectangular footprint
        hex_pitch_x = max(sx, sz) * 1.16 + eps
        hex_pitch_z = max(sx, sz) + eps
        out = []
        for q, r in _hex_ring_coords(count):
            dx = (q + r * 0.5) * hex_pitch_x
            dz = r * hex_pitch_z
            out.append((dx, 0.0, dz, 0.0))
        return out

    if area == "scatter":
        seed = int(opts.get("seed", 42))
        rng = random.Random(seed)
        min_span = math.sqrt(count) * max(sx, sz) * 1.25
        radius = max(float(opts.get("radius", min_span)), max(sx, sz) * 0.5)
        placed_xz: list[tuple[float, float]] = []
        out = []
        attempts = 0
        while len(out) < count:
            ang = rng.uniform(0.0, 2.0 * math.pi)
            dist = radius * math.sqrt(rng.random())
            dx = dist * math.cos(ang)
            dz = dist * math.sin(ang)
            if not any(abs(dx - px) < sx and abs(dz - pz) < sz for px, pz in placed_xz):
                placed_xz.append((dx, dz))
                out.append((dx, 0.0, dz, 0.0))
                attempts = 0
            else:
                attempts += 1
                if attempts >= 40:
                    radius *= 1.2
                    attempts = 0
        return out

    if area == "terrain":
        seed = int(opts.get("seed", 42))
        layers = max(1, int(opts.get("layers", 3)))
        coords = _square_spiral_coords(count)
        phase = (seed % 1000) * 0.13
        out = []
        for gx, gz in coords:
            # Smooth deterministic wave height quantized to whole block steps
            wave = (
                math.sin(gx * 0.7 + phase)
                + math.cos(gz * 0.7 - phase * 0.6)
                + 0.5 * math.sin((gx + gz) * 0.45 + phase * 1.3)
            )
            norm = (wave + 2.5) / 5.0
            level = int(round(max(0.0, min(1.0, norm)) * (layers - 1)))
            out.append((gx * sx, level * bh, gz * sz, 0.0))
        return out

    if area == "cube_grid":
        side = max(1, math.ceil(count ** (1.0 / 3.0)))
        cols = max(1, int(opts.get("cols") or side))
        layers = max(1, int(opts.get("layers") or side))
        x0 = -((cols - 1) * sx) / 2.0
        z0 = -((layers - 1) * sz) / 2.0
        out = []
        per_floor = cols * layers
        for i in range(count):
            y_idx = i // per_floor
            rem = i % per_floor
            z_idx = rem // cols
            x_idx = rem % cols
            out.append((x0 + x_idx * sx, y_idx * sy, z0 + z_idx * sz, 0.0))
        return out

    raise ValueError(
        f"Unknown area type '{area}'. Supported: {', '.join(AREA_TYPES)}"
    )


def materialize_clones(
    source: Mesh,
    count: int,
    area: str = "expand",
    **opts: Any,
) -> Mesh:
    """Clone `source` `count` times arranged in `area` with zero AABB overlap."""
    if count < 1:
        raise ValueError("count() must be an integer >= 1")
    area_key = str(area).strip().lower()
    if area_key not in AREA_TYPES:
        raise ValueError(
            f"Unknown area type '{area_key}'. Supported: {', '.join(AREA_TYPES)}"
        )

    clean_opts = {k: v for k, v in opts.items() if v is not None}
    bw, bh, bd = source.size()
    bw = max(bw, 1e-4)
    bh = max(bh, 1e-4)
    bd = max(bd, 1e-4)

    offsets = _compute_offsets(count, area_key, bw, bh, bd, clean_opts)
    parts: list[MeshPart] = []

    for idx, (dx, dy, dz, rot_y) in enumerate(offsets, start=1):
        inst = transform_rotate(source, 0.0, rot_y, 0.0) if abs(rot_y) > 1e-6 else source
        inst = transform_move(inst, dx, dy, dz)
        for p in inst.parts:
            part_name = p.name if count == 1 else f"{p.name}_{idx}"
            parts.append(MeshPart(
                name=part_name,
                vertices=p.vertices,
                faces=p.faces,
                color=p.color,
                material=p.material,
                material_scale=p.material_scale,
            ))

    spec = CloneSpec(
        source=source,
        count=count,
        area=area_key,
        options=tuple(sorted(clean_opts.items())),
    )
    return Mesh(tuple(parts), clone_spec=spec)
