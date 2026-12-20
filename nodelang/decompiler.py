"""3D Mesh -> NodeLang (.node) decompiler / compiler.

Analyzes an imported `Mesh` (from .obj, .stl, .off, .ply, .glb, .gltf, or .3mf)
and generates clean, editable NodeLang indented-pipeline source code. Recognizes
common primitives (`cube`, `plane`, `sphere`, `cylinder`, `cone`, `pyramid`)
and gracefully falls back to `load("...")` for complex sculpted meshes.
"""

from __future__ import annotations

import math
import re
from typing import Any

from .exporters import triangulate_face
from .geometry import Mesh, MeshPart, Vec3, part_bounds

_RESERVED_KEYWORDS = frozenset({
    "create", "let", "fn", "return", "if", "else", "for", "in",
    "true", "false", "True", "False", "null", "PI", "pi", "TAU",
    "cube", "sphere", "cylinder", "cone", "pyramid", "plane",
    "move", "translate", "rotate", "scale", "name", "color", "material",
    "merge", "group", "export", "load", "info", "template", "pub",
    "import", "clone", "count", "area",
})


def _fmt(value: float) -> str:
    v = round(float(value), 4)
    if abs(v) < 1e-4:
        return "0"
    if abs(v - round(v)) < 1e-4:
        return str(int(round(v)))
    return f"{v:.4f}".rstrip("0").rstrip(".")


def _rgb_to_hex(rgb: Vec3) -> str:
    r = max(0, min(255, int(round(rgb[0] * 255))))
    g = max(0, min(255, int(round(rgb[1] * 255))))
    b = max(0, min(255, int(round(rgb[2] * 255))))
    return f"#{r:02X}{g:02X}{b:02X}"


def _sanitize_var(name: str, used: set[str], fallback: str = "part") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", name.strip().lower()).strip("_")
    if not cleaned:
        cleaned = fallback
    if cleaned[0].isdigit():
        cleaned = f"p_{cleaned}"
    if cleaned in _RESERVED_KEYWORDS:
        cleaned = f"{cleaned}_part"
    candidate = cleaned
    idx = 2
    while candidate in used or candidate in _RESERVED_KEYWORDS:
        candidate = f"{cleaned}_{idx}"
        idx += 1
    used.add(candidate)
    return candidate


def _escape_str(s: str) -> str:
    return s.replace("\\", "/").replace('"', '\\"')


def _signed_volume(part: MeshPart) -> float:
    verts = part.vertices
    total = 0.0
    for face in part.faces:
        for i0, i1, i2 in triangulate_face(face):
            x0, y0, z0 = verts[i0]
            x1, y1, z1 = verts[i1]
            x2, y2, z2 = verts[i2]
            cx = y1 * z2 - z1 * y2
            cy = z1 * x2 - x1 * z2
            cz = x1 * y2 - y1 * x2
            total += x0 * cx + y0 * cy + z0 * cz
    return abs(total) / 6.0


def _unique_positions(verts: tuple[Vec3, ...], eps: float = 1e-4) -> list[Vec3]:
    uniq: list[Vec3] = []
    seen: set[tuple[int, int, int]] = set()
    inv = 1.0 / max(eps, 1e-6)
    for x, y, z in verts:
        key = (int(round(x * inv)), int(round(y * inv)), int(round(z * inv)))
        if key not in seen:
            seen.add(key)
            uniq.append((x, y, z))
    return uniq


def _classify_part(part: MeshPart) -> tuple[str, str | None, Vec3]:
    """Classify a MeshPart into (kind, primitive_expr_or_None, center_xyz)."""
    mn, mx = part_bounds(part)
    cx = (mn[0] + mx[0]) * 0.5
    cy = (mn[1] + mx[1]) * 0.5
    cz = (mn[2] + mx[2]) * 0.5
    w = mx[0] - mn[0]
    h = mx[1] - mn[1]
    d = mx[2] - mn[2]
    max_dim = max(w, h, d, 1e-6)
    tol = max_dim * 0.015
    center = (cx, cy, cz)

    if not part.vertices or not part.faces:
        return ("mesh_load", None, center)

    uniq = _unique_positions(part.vertices, eps=max(max_dim * 1e-4, 1e-5))

    # 1. Flat horizontal plane on XZ
    if h <= max(w, d, 1.0) * 1e-4 and w > 1e-5 and d > 1e-5:
        return ("plane", f"plane({_fmt(w)}, {_fmt(d)})", center)

    if w <= 1e-5 or h <= 1e-5 or d <= 1e-5:
        return ("mesh_load", None, center)

    # 2. Axis-aligned box / cube
    bbox_vol = w * h * d
    mesh_vol = _signed_volume(part)
    if bbox_vol > 1e-9 and abs(mesh_vol - bbox_vol) / bbox_vol < 0.03:
        on_face = True
        for vx, vy, vz in uniq:
            near_x = abs(vx - mn[0]) <= tol or abs(vx - mx[0]) <= tol
            near_y = abs(vy - mn[1]) <= tol or abs(vy - mx[1]) <= tol
            near_z = abs(vz - mn[2]) <= tol or abs(vz - mx[2]) <= tol
            if not (near_x or near_y or near_z):
                on_face = False
                break
        if on_face:
            # Verify vertices sit on corners (at least 2 axes on boundary)
            all_corners = all(
                (int(abs(vx - mn[0]) <= tol or abs(vx - mx[0]) <= tol)
                 + int(abs(vy - mn[1]) <= tol or abs(vy - mx[1]) <= tol)
                 + int(abs(vz - mn[2]) <= tol or abs(vz - mx[2]) <= tol)) >= 2
                for vx, vy, vz in uniq
            )
            if all_corners:
                if abs(w - h) <= tol and abs(w - d) <= tol:
                    avg = (w + h + d) / 3.0
                    return ("cube", f"cube({_fmt(avg)})", center)
                return ("cube", f"cube({_fmt(w)}, {_fmt(h)}, {_fmt(d)})", center)

    # 3. Pyramid or Cone (single apex at top, flat ring base at bottom)
    top_verts = [v for v in uniq if abs(v[1] - mx[1]) <= tol]
    bot_verts = [v for v in uniq if abs(v[1] - mn[1]) <= tol]
    other_verts = [v for v in uniq if abs(v[1] - mx[1]) > tol and abs(v[1] - mn[1]) > tol]

    if not other_verts and len(top_verts) == 1 and len(bot_verts) >= 3:
        apex = top_verts[0]
        bot_ring = [v for v in bot_verts if math.hypot(v[0] - cx, v[2] - cz) > max_dim * 0.03]
        if len(bot_ring) >= 3 and math.hypot(apex[0] - cx, apex[2] - cz) <= max_dim * 0.05:
            radii = [math.hypot(v[0] - cx, v[2] - cz) for v in bot_ring]
            r_avg = sum(radii) / len(radii)
            if r_avg > 1e-5 and all(abs(r - r_avg) / r_avg <= 0.06 for r in radii):
                n = len(bot_ring)
                if n == 4 and abs(w - d) <= max_dim * 0.06:
                    return ("pyramid", f"pyramid(base: {_fmt((w + d) * 0.5)}, height: {_fmt(h)}, sides: 4)", center)
                if 3 <= n <= 8:
                    side_len = 2.0 * r_avg * math.sin(math.pi / n)
                    return ("pyramid", f"pyramid(base: {_fmt(side_len)}, height: {_fmt(h)}, sides: {n})", center)
                return ("cone", f"cone(radius: {_fmt(r_avg)}, height: {_fmt(h)}, segments: {n})", center)

    # 4. Cylinder or Frustum (flat bottom & top rings; ignore optional cap centers)
    if not other_verts and len(top_verts) >= 3 and len(bot_verts) >= 3:
        top_ring = [v for v in top_verts if math.hypot(v[0] - cx, v[2] - cz) > max_dim * 0.03]
        bot_ring = [v for v in bot_verts if math.hypot(v[0] - cx, v[2] - cz) > max_dim * 0.03]
        if len(top_ring) >= 3 and len(bot_ring) == len(top_ring):
            r_tops = [math.hypot(v[0] - cx, v[2] - cz) for v in top_ring]
            r_bots = [math.hypot(v[0] - cx, v[2] - cz) for v in bot_ring]
            rt = sum(r_tops) / len(r_tops)
            rb = sum(r_bots) / len(r_bots)
            if (
                rt > 1e-5
                and rb > 1e-5
                and all(abs(r - rt) / rt <= 0.05 for r in r_tops)
                and all(abs(r - rb) / rb <= 0.05 for r in r_bots)
            ):
                segs = len(bot_ring)
                if abs(rt - rb) <= max_dim * 0.01:
                    return ("cylinder", f"cylinder(radius: {_fmt(rb)}, height: {_fmt(h)}, segments: {segs})", center)
                return (
                    "cylinder",
                    f"cylinder(radius: {_fmt(rb)}, height: {_fmt(h)}, segments: {segs}, radius_top: {_fmt(rt)})",
                    center,
                )

    # 5. UV / Regular Sphere
    if abs(w - h) <= max_dim * 0.06 and abs(w - d) <= max_dim * 0.06:
        r_avg = (w + h + d) / 6.0
        dists = [math.sqrt((v[0] - cx) ** 2 + (v[1] - cy) ** 2 + (v[2] - cz) ** 2) for v in uniq]
        if r_avg > 1e-5 and all(abs(dist - r_avg) / r_avg <= 0.05 for dist in dists):
            return ("sphere", f"sphere(radius: {_fmt(r_avg)}, segments: 16, rings: 12)", center)

    return ("mesh_load", None, center)


def _format_part_pipeline(
    var_name: str,
    expr: str,
    center: Vec3 | None,
    color: Vec3 | None,
    label: str,
) -> str:
    steps: list[str] = []
    if center is not None:
        cx, cy, cz = center
        if abs(cx) > 1e-4 or abs(cy) > 1e-4 or abs(cz) > 1e-4:
            steps.append(f"    move({_fmt(cx)}, {_fmt(cy)}, {_fmt(cz)})")
    if color is not None:
        steps.append(f'    color("{_rgb_to_hex(color)}")')
    steps.append(f'    name("{_escape_str(label)}")')
    return f"create {var_name} = {expr}:\n" + "\n".join(steps)


def decompile_mesh_to_nodelang(
    mesh: Mesh,
    *,
    source_label: str = "model",
    source_rel_path: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """Compile a 3D `Mesh` into editable NodeLang (`.node`) source code.

    Returns `(source_code, summary_dict)`.
    """
    classified = [_classify_part(p) for p in mesh.parts]
    prim_count = sum(1 for kind, _, _ in classified if kind != "mesh_load")
    fallback_count = len(classified) - prim_count
    size = mesh.size()

    summary: dict[str, Any] = {
        "parts": mesh.part_count,
        "vertices": mesh.vertex_count,
        "faces": mesh.face_count,
        "primitivesDetected": prim_count,
        "fallbackLoaded": fallback_count,
        "needsSourceFile": fallback_count > 0,
        "kinds": [kind for kind, _, _ in classified],
    }

    header = [
        f"// Compiled from: {source_label}",
        f"// Parts: {mesh.part_count} | Vertices: {mesh.vertex_count} | Faces: {mesh.face_count} "
        f"| Size: {_fmt(size[0])} x {_fmt(size[1])} x {_fmt(size[2])}",
    ]

    # Empty mesh guard
    if not mesh.parts:
        code = "\n".join(header) + "\n\n// Source file had no geometry.\n"
        return code, summary

    # If any part is an arbitrary/complex mesh, emit a faithful load() wrapper
    # so the generated .node script always runs and reproduces the entire model.
    if fallback_count > 0 and source_rel_path:
        load_ref = _escape_str(source_rel_path)
        var_name = _sanitize_var(source_label.rsplit(".", 1)[0], set(), "imported_model")
        first_color = mesh.parts[0].color if mesh.part_count == 1 else None
        if mesh.part_count > 1:
            unique_colors = {p.color for p in mesh.parts}
            if len(unique_colors) == 1:
                first_color = next(iter(unique_colors))
        lines = header + [
            f"// Note: {fallback_count}/{mesh.part_count} part(s) use complex geometry, wrapped with load().",
            "",
            f'create {var_name} = load("{load_ref}"):',
            "    move(0, 0, 0)",
            "    rotate(0, 0, 0)",
            "    scale(1, 1, 1)",
        ]
        if first_color is not None:
            lines.append(f'    color("{_rgb_to_hex(first_color)}")')
        lines.extend([
            f'    name("{_escape_str(source_label.rsplit(".", 1)[0])}")',
            "    info()",
            "",
        ])
        return "\n".join(lines), summary

    # Pure primitive reconstruction!
    header.append(f"// Reconstructed {prim_count}/{mesh.part_count} native NodeLang primitive(s)")
    blocks: list[str] = ["\n".join(header)]
    used_vars: set[str] = set()
    var_names: list[str] = []

    for part, (kind, expr, center) in zip(mesh.parts, classified):
        var_name = _sanitize_var(part.name, used_vars, fallback=kind if kind != "mesh_load" else "part")
        var_names.append(var_name)
        if expr is not None:
            blocks.append(_format_part_pipeline(var_name, expr, center, part.color, part.name))
        else:
            # Fallback without source_rel_path: approximate with bounding-box cube so code still runs
            mn, mx = part_bounds(part)
            w = max(mx[0] - mn[0], 0.01)
            h = max(mx[1] - mn[1], 0.01)
            d = max(mx[2] - mn[2], 0.01)
            blocks.append(
                f"// Approximate bounding box for '{part.name}' (complex mesh)\n"
                + _format_part_pipeline(var_name, f"cube({_fmt(w)}, {_fmt(h)}, {_fmt(d)})", center, part.color, part.name)
            )

    if len(var_names) == 1:
        blocks.append(f"{var_names[0]}:\n    info()")
    else:
        blocks.append(f"merge({', '.join(var_names)}):\n    info()")

    return "\n\n".join(blocks) + "\n", summary
