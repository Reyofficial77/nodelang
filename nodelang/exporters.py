"""Pure-Python native exporters for 13 major 3D formats.

All exporters operate on NodeLang's immutable right-handed Y-up CCW `Mesh`.
Designed with stdlib-only code so each format ports cleanly 1:1 to Rust v1.
"""

from __future__ import annotations

import base64
import io
import json
import math
import os
import re
import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from xml.sax.saxutils import escape as xml_escape

from .geometry import Face, Mesh, MeshPart, Vec3, compute_triangle_uvs, part_bounds, to_obj


# ---------------------------------------------------------------------------
# Shared geometry helpers
# ---------------------------------------------------------------------------

def _fmt(value: float) -> str:
    v = round(float(value), 6)
    if v == 0.0:
        v = 0.0
    return f"{v:.6g}" if abs(v) >= 1e5 or (0 < abs(v) < 1e-4) else str(v)


def triangulate_face(face: Face) -> list[tuple[int, int, int]]:
    """Fan-triangulate an n-gon face (n >= 3) preserving winding order."""
    if len(face) < 3:
        return []
    v0 = face[0]
    return [(v0, face[i], face[i + 1]) for i in range(1, len(face) - 1)]


def _cross_raw(v0: Vec3, v1: Vec3, v2: Vec3) -> Vec3:
    ax, ay, az = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
    bx, by, bz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
    return (ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx)


def triangle_normal(v0: Vec3, v1: Vec3, v2: Vec3) -> Vec3:
    """Return unit outward normal for CCW triangle (v0, v1, v2)."""
    nx, ny, nz = _cross_raw(v0, v1, v2)
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length < 1e-12:
        return (0.0, 1.0, 0.0)
    return (nx / length, ny / length, nz / length)


def compute_vertex_normals(part: MeshPart) -> list[Vec3]:
    """Compute area-weighted vertex normals for a MeshPart."""
    acc = [[0.0, 0.0, 0.0] for _ in part.vertices]
    for face in part.faces:
        for i0, i1, i2 in triangulate_face(face):
            nx, ny, nz = _cross_raw(part.vertices[i0], part.vertices[i1], part.vertices[i2])
            for idx in (i0, i1, i2):
                acc[idx][0] += nx
                acc[idx][1] += ny
                acc[idx][2] += nz

    normals: list[Vec3] = []
    for nx, ny, nz in acc:
        length = math.sqrt(nx * nx + ny * ny + nz * nz)
        if length < 1e-12:
            normals.append((0.0, 1.0, 0.0))
        else:
            normals.append((nx / length, ny / length, nz / length))
    return normals


def flatten_mesh(mesh: Mesh) -> tuple[list[Vec3], list[Face]]:
    """Flatten all MeshParts into one vertex list and 0-based face list."""
    vertices: list[Vec3] = []
    faces: list[Face] = []
    offset = 0
    for part in mesh.parts:
        vertices.extend(part.vertices)
        for face in part.faces:
            faces.append(tuple(idx + offset for idx in face))
        offset += len(part.vertices)
    return vertices, faces


def _sanitize_ident(name: str, fallback: str = "object") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", name.strip()).strip("_")
    if not cleaned:
        return fallback
    if cleaned[0].isdigit():
        return f"_{cleaned}"
    return cleaned


def _unique_names(parts: tuple[MeshPart, ...]) -> list[str]:
    seen: dict[str, int] = {}
    out: list[str] = []
    for i, part in enumerate(parts, start=1):
        base = _sanitize_ident(part.name, f"object_{i}")
        count = seen.get(base, 0) + 1
        seen[base] = count
        out.append(base if count == 1 else f"{base}_{count}")
    return out


def _srgb_to_linear(c: float) -> float:
    x = max(0.0, min(1.0, float(c)))
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def _color_key(rgb: Vec3) -> tuple[int, int, int]:
    return (
        int(round(max(0.0, min(1.0, rgb[0])) * 255)),
        int(round(max(0.0, min(1.0, rgb[1])) * 255)),
        int(round(max(0.0, min(1.0, rgb[2])) * 255)),
    )


def _has_colors(mesh: Mesh) -> bool:
    return any(p.color is not None for p in mesh.parts)


def _has_materials_or_colors(mesh: Mesh) -> bool:
    return any(p.color is not None or p.material is not None for p in mesh.parts)


def _image_mime_type(path: str | Path) -> str:
    ext = Path(path).suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    if ext == ".bmp":
        return "image/bmp"
    if ext == ".gif":
        return "image/gif"
    return "image/png"


def _relative_texture_ref(material_path: str, output_dir: Path | None) -> str:
    if output_dir is None:
        return material_path.replace("\\", "/")
    try:
        rel = os.path.relpath(material_path, start=str(output_dir))
        return rel.replace("\\", "/")
    except ValueError:
        return material_path.replace("\\", "/")


# ---------------------------------------------------------------------------
# 1. Wavefront OBJ (.obj) + optional companion .mtl when colored/textured
# ---------------------------------------------------------------------------

def to_obj_with_mtl(
    mesh: Mesh,
    mtl_filename: str,
    output_dir: Path | None = None,
) -> tuple[str, str]:
    """Serialize a colored/textured Mesh into (obj_text, mtl_text)."""
    mat_index: dict[tuple[tuple[int, int, int] | None, str | None], str] = {}
    mtl_lines: list[str] = ["# Generated by NodeLang"]
    obj_lines: list[str] = ["# Generated by NodeLang", f"mtllib {mtl_filename}"]
    v_offset = 1
    vt_offset = 1

    for part in mesh.parts:
        clean_name = re.sub(r"\s+", "_", part.name.strip()) or "object"
        obj_lines.append(f"o {clean_name}")
        has_tex = part.material is not None

        if part.color is not None or has_tex:
            ck = _color_key(part.color) if part.color is not None else None
            tex_ref = _relative_texture_ref(part.material, output_dir) if part.material is not None else None
            mkey = (ck, tex_ref)
            mat_name = mat_index.get(mkey)
            if mat_name is None:
                if tex_ref is not None:
                    stem = _sanitize_ident(Path(tex_ref).stem, "tex")
                    suffix = f"_{ck[0]:02x}{ck[1]:02x}{ck[2]:02x}" if ck is not None else ""
                    mat_name = f"mat_{stem}{suffix}"
                else:
                    assert ck is not None
                    mat_name = f"mat_{ck[0]:02x}{ck[1]:02x}{ck[2]:02x}"
                # Ensure unique material name even if two textures share a stem
                if mat_name in mat_index.values():
                    mat_name = f"{mat_name}_{len(mat_index) + 1}"
                mat_index[mkey] = mat_name
                r, g, b = part.color if part.color is not None else (1.0, 1.0, 1.0)
                mtl_lines.extend([
                    "",
                    f"newmtl {mat_name}",
                    f"Ka {_fmt(r * 0.2)} {_fmt(g * 0.2)} {_fmt(b * 0.2)}",
                    f"Kd {_fmt(r)} {_fmt(g)} {_fmt(b)}",
                    "Ks 0.15 0.15 0.15",
                    "Ns 24.0",
                    "d 1.0",
                    "illum 2",
                ])
                if tex_ref is not None:
                    mtl_lines.append(f"map_Kd {tex_ref}")
            obj_lines.append(f"usemtl {mat_name}")

        for x, y, z in part.vertices:
            obj_lines.append(f"v {_fmt(x)} {_fmt(y)} {_fmt(z)}")

        if has_tex:
            bounds = part_bounds(part)
            verts = part.vertices
            face_uv_lines: list[str] = []
            for face in part.faces:
                tris = triangulate_face(face)
                if not tris:
                    continue
                n = triangle_normal(verts[tris[0][0]], verts[tris[0][1]], verts[tris[0][2]])
                mn, mx = bounds
                w = max(mx[0] - mn[0], 1e-6)
                h = max(mx[1] - mn[1], 1e-6)
                d = max(mx[2] - mn[2], 1e-6)
                sx, sy = part.material_scale
                ax, ay, az = abs(n[0]), abs(n[1]), abs(n[2])
                vt_indices: list[str] = []
                for idx in face:
                    vx, vy, vz = verts[idx]
                    if ax >= ay and ax >= az:
                        u, tv = ((vz - mn[2]) / d) * sx, ((vy - mn[1]) / h) * sy
                    elif ay >= ax and ay >= az:
                        u, tv = ((vx - mn[0]) / w) * sx, ((vz - mn[2]) / d) * sy
                    else:
                        u, tv = ((vx - mn[0]) / w) * sx, ((vy - mn[1]) / h) * sy
                    obj_lines.append(f"vt {_fmt(u)} {_fmt(tv)}")
                    vt_indices.append(f"{idx + v_offset}/{vt_offset}")
                    vt_offset += 1
                face_uv_lines.append("f " + " ".join(vt_indices))
            obj_lines.extend(face_uv_lines)
        else:
            for face in part.faces:
                obj_lines.append("f " + " ".join(str(idx + v_offset) for idx in face))
        v_offset += len(part.vertices)

    return "\n".join(obj_lines) + "\n", "\n".join(mtl_lines) + "\n"


# ---------------------------------------------------------------------------
# 2. STL (.stl) - Binary (default) & ASCII
# ---------------------------------------------------------------------------

def to_stl_binary(mesh: Mesh) -> bytes:
    """Serialize mesh as Binary STL (header must not start with b'solid ')."""
    header = b"Generated by NodeLang".ljust(80, b"\x00")
    tris: list[tuple[Vec3, Vec3, Vec3, Vec3]] = []
    for part in mesh.parts:
        verts = part.vertices
        for face in part.faces:
            for i0, i1, i2 in triangulate_face(face):
                v0, v1, v2 = verts[i0], verts[i1], verts[i2]
                tris.append((triangle_normal(v0, v1, v2), v0, v1, v2))

    buf = bytearray()
    buf.extend(header)
    buf.extend(struct.pack("<I", len(tris)))
    for n, v0, v1, v2 in tris:
        buf.extend(struct.pack(
            "<12fH",
            n[0], n[1], n[2],
            v0[0], v0[1], v0[2],
            v1[0], v1[1], v1[2],
            v2[0], v2[1], v2[2],
            0,
        ))
    return bytes(buf)


def to_stl_ascii(mesh: Mesh) -> str:
    """Serialize mesh as ASCII STL."""
    lines: list[str] = ["solid nodelang"]
    for part in mesh.parts:
        verts = part.vertices
        for face in part.faces:
            for i0, i1, i2 in triangulate_face(face):
                v0, v1, v2 = verts[i0], verts[i1], verts[i2]
                n = triangle_normal(v0, v1, v2)
                lines.append(f"  facet normal {_fmt(n[0])} {_fmt(n[1])} {_fmt(n[2])}")
                lines.append("    outer loop")
                lines.append(f"      vertex {_fmt(v0[0])} {_fmt(v0[1])} {_fmt(v0[2])}")
                lines.append(f"      vertex {_fmt(v1[0])} {_fmt(v1[1])} {_fmt(v1[2])}")
                lines.append(f"      vertex {_fmt(v2[0])} {_fmt(v2[1])} {_fmt(v2[2])}")
                lines.append("    endloop")
                lines.append("  endfacet")
    lines.append("endsolid nodelang")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 3. PLY (.ply) - ASCII PLY 1.0
# ---------------------------------------------------------------------------

def to_ply(mesh: Mesh) -> str:
    use_color = _has_colors(mesh)
    vertices: list[Vec3] = []
    vert_colors: list[tuple[int, int, int]] = []
    faces: list[Face] = []
    offset = 0
    for part in mesh.parts:
        vertices.extend(part.vertices)
        c = _color_key(part.color) if part.color is not None else (204, 204, 204)
        vert_colors.extend([c] * len(part.vertices))
        for face in part.faces:
            faces.append(tuple(idx + offset for idx in face))
        offset += len(part.vertices)

    lines = [
        "ply",
        "format ascii 1.0",
        "comment Generated by NodeLang",
        f"element vertex {len(vertices)}",
        "property float x",
        "property float y",
        "property float z",
    ]
    if use_color:
        lines.extend([
            "property uchar red",
            "property uchar green",
            "property uchar blue",
        ])
    lines.extend([
        f"element face {len(faces)}",
        "property list uchar int vertex_indices",
        "end_header",
    ])
    for (x, y, z), (cr, cg, cb) in zip(vertices, vert_colors):
        if use_color:
            lines.append(f"{_fmt(x)} {_fmt(y)} {_fmt(z)} {cr} {cg} {cb}")
        else:
            lines.append(f"{_fmt(x)} {_fmt(y)} {_fmt(z)}")
    for face in faces:
        lines.append(f"{len(face)} " + " ".join(str(idx) for idx in face))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 4 & 5. glTF 2.0 (.gltf) & GLB 2.0 (.glb)
# ---------------------------------------------------------------------------

def _build_gltf_payload(mesh: Mesh) -> tuple[dict[str, Any], bytes]:
    bin_buf = bytearray()
    buffer_views: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []
    gltf_meshes: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []
    materials: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []
    textures: list[dict[str, Any]] = []
    image_map: dict[str, int] = {}
    mat_map: dict[tuple[tuple[int, int, int] | None, str | None], int] = {}
    names = _unique_names(mesh.parts)

    def _align4() -> None:
        pad = (-len(bin_buf)) % 4
        if pad:
            bin_buf.extend(b"\x00" * pad)

    def _push_view(raw: bytes, target: int | None = None) -> tuple[int, int]:
        _align4()
        offset = len(bin_buf)
        bin_buf.extend(raw)
        bv_idx = len(buffer_views)
        view: dict[str, Any] = {
            "buffer": 0,
            "byteOffset": offset,
            "byteLength": len(raw),
        }
        if target is not None:
            view["target"] = target
        buffer_views.append(view)
        return bv_idx, len(raw)

    def _ensure_texture(tex_path: str) -> int | None:
        p = Path(tex_path)
        if not p.is_file():
            return None
        key = str(p.resolve())
        existing = image_map.get(key)
        if existing is not None:
            return existing
        raw = p.read_bytes()
        bv_idx, _ = _push_view(raw, target=None)  # glTF spec: image bufferView omits target
        img_idx = len(images)
        images.append({
            "bufferView": bv_idx,
            "mimeType": _image_mime_type(p),
            "name": p.name,
        })
        tex_idx = len(textures)
        textures.append({"sampler": 0, "source": img_idx})
        image_map[key] = tex_idx
        return tex_idx

    for part_name, part in zip(names, mesh.parts):
        if not part.vertices or not part.faces:
            continue

        tex_idx = _ensure_texture(part.material) if part.material is not None else None
        use_tex = tex_idx is not None

        pos_bytes = bytearray()
        norm_bytes = bytearray()
        uv_bytes = bytearray()
        xs: list[float] = []
        ys: list[float] = []
        zs: list[float] = []
        indices: list[int] = []

        if use_tex:
            # Flat per-triangle vertices for sharp box normals and seam-free UVs
            bounds = part_bounds(part)
            verts = part.vertices
            cursor = 0
            for face in part.faces:
                for i0, i1, i2 in triangulate_face(face):
                    v0, v1, v2 = verts[i0], verts[i1], verts[i2]
                    n = triangle_normal(v0, v1, v2)
                    uv0, uv1, uv2 = compute_triangle_uvs(part, v0, v1, v2, n, bounds)
                    for (vx, vy, vz), (u, tv) in ((v0, uv0), (v1, uv1), (v2, uv2)):
                        fx, fy, fz = float(vx), float(vy), float(vz)
                        pos_bytes.extend(struct.pack("<3f", fx, fy, fz))
                        norm_bytes.extend(struct.pack("<3f", float(n[0]), float(n[1]), float(n[2])))
                        # glTF UV origin is top-left -> flip V
                        uv_bytes.extend(struct.pack("<2f", float(u), float(1.0 - tv)))
                        xs.append(fx)
                        ys.append(fy)
                        zs.append(fz)
                    indices.extend((cursor, cursor + 1, cursor + 2))
                    cursor += 3
            if not indices:
                continue
            vert_count = cursor
        else:
            for face in part.faces:
                for tri in triangulate_face(face):
                    indices.extend(tri)
            if not indices:
                continue
            normals = compute_vertex_normals(part)
            for (x, y, z), (nx, ny, nz) in zip(part.vertices, normals):
                fx, fy, fz = float(x), float(y), float(z)
                pos_bytes.extend(struct.pack("<3f", fx, fy, fz))
                norm_bytes.extend(struct.pack("<3f", float(nx), float(ny), float(nz)))
                xs.append(fx)
                ys.append(fy)
                zs.append(fz)
            vert_count = len(part.vertices)

        idx_bytes = struct.pack(f"<{len(indices)}I", *indices)

        # ARRAY_BUFFER = 34962, ELEMENT_ARRAY_BUFFER = 34963
        pos_bv, _ = _push_view(bytes(pos_bytes), 34962)
        norm_bv, _ = _push_view(bytes(norm_bytes), 34962)
        idx_bv, _ = _push_view(idx_bytes, 34963)

        pos_acc = len(accessors)
        accessors.append({
            "bufferView": pos_bv,
            "componentType": 5126,  # FLOAT
            "count": vert_count,
            "type": "VEC3",
            "min": [min(xs), min(ys), min(zs)],
            "max": [max(xs), max(ys), max(zs)],
        })

        norm_acc = len(accessors)
        accessors.append({
            "bufferView": norm_bv,
            "componentType": 5126,  # FLOAT
            "count": vert_count,
            "type": "VEC3",
        })

        attributes: dict[str, int] = {
            "POSITION": pos_acc,
            "NORMAL": norm_acc,
        }

        if use_tex:
            uv_bv, _ = _push_view(bytes(uv_bytes), 34962)
            uv_acc = len(accessors)
            accessors.append({
                "bufferView": uv_bv,
                "componentType": 5126,  # FLOAT
                "count": vert_count,
                "type": "VEC2",
            })
            attributes["TEXCOORD_0"] = uv_acc

        idx_acc = len(accessors)
        accessors.append({
            "bufferView": idx_bv,
            "componentType": 5125,  # UNSIGNED_INT
            "count": len(indices),
            "type": "SCALAR",
            "min": [min(indices)],
            "max": [max(indices)],
        })

        primitive: dict[str, Any] = {
            "attributes": attributes,
            "indices": idx_acc,
            "mode": 4,  # TRIANGLES
        }

        if part.color is not None or use_tex:
            ck = _color_key(part.color) if part.color is not None else None
            tex_key = str(Path(part.material).resolve()) if (use_tex and part.material is not None) else None
            mkey = (ck, tex_key)
            mat_idx = mat_map.get(mkey)
            if mat_idx is None:
                mat_idx = len(materials)
                mat_map[mkey] = mat_idx
                pbr: dict[str, Any] = {
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.65,
                }
                if part.color is not None:
                    pbr["baseColorFactor"] = [
                        round(_srgb_to_linear(part.color[0]), 6),
                        round(_srgb_to_linear(part.color[1]), 6),
                        round(_srgb_to_linear(part.color[2]), 6),
                        1.0,
                    ]
                else:
                    pbr["baseColorFactor"] = [1.0, 1.0, 1.0, 1.0]
                if use_tex:
                    pbr["baseColorTexture"] = {"index": tex_idx}
                if tex_key is not None:
                    mname = f"mat_{_sanitize_ident(Path(tex_key).stem, 'tex')}"
                else:
                    assert ck is not None
                    mname = f"mat_{ck[0]:02x}{ck[1]:02x}{ck[2]:02x}"
                materials.append({
                    "name": mname,
                    "pbrMetallicRoughness": pbr,
                })
            primitive["material"] = mat_idx

        mesh_idx = len(gltf_meshes)
        gltf_meshes.append({
            "name": part_name,
            "primitives": [primitive],
        })
        nodes.append({"name": part_name, "mesh": mesh_idx})

    gltf: dict[str, Any] = {
        "asset": {"version": "2.0", "generator": "NodeLang"},
        "scene": 0,
        "scenes": [{"name": "Scene", "nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": gltf_meshes,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_buf)}],
    }
    if materials:
        gltf["materials"] = materials
    if images:
        gltf["images"] = images
        gltf["textures"] = textures
        gltf["samplers"] = [{
            "magFilter": 9729,  # LINEAR
            "minFilter": 9987,  # LINEAR_MIPMAP_LINEAR
            "wrapS": 10497,     # REPEAT
            "wrapT": 10497,     # REPEAT
        }]
    return gltf, bytes(bin_buf)


def to_gltf(mesh: Mesh) -> str:
    """Serialize mesh as a self-contained glTF 2.0 JSON file (base64 buffer URI)."""
    gltf, bin_data = _build_gltf_payload(mesh)
    if bin_data:
        b64 = base64.b64encode(bin_data).decode("ascii")
        gltf["buffers"][0]["uri"] = f"data:application/octet-stream;base64,{b64}"
    else:
        gltf["buffers"] = []
    return json.dumps(gltf, indent=2) + "\n"


def to_glb(mesh: Mesh) -> bytes:
    """Serialize mesh as a binary glTF 2.0 (.glb) container."""
    gltf, bin_data = _build_gltf_payload(mesh)
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_pad = (-len(json_bytes)) % 4
    json_chunk = json_bytes + (b" " * json_pad)

    bin_pad = (-len(bin_data)) % 4
    bin_chunk = bin_data + (b"\x00" * bin_pad)

    total_len = 12 + 8 + len(json_chunk) + 8 + len(bin_chunk)
    out = bytearray()
    out.extend(struct.pack("<4sII", b"glTF", 2, total_len))
    out.extend(struct.pack("<II", len(json_chunk), 0x4E4F534A))  # JSON
    out.extend(json_chunk)
    out.extend(struct.pack("<II", len(bin_chunk), 0x004E4942))   # BIN\0
    out.extend(bin_chunk)
    return bytes(out)


# ---------------------------------------------------------------------------
# 6. 3MF (.3mf) - ZIP container with 3D Manufacturing Format XML
# ---------------------------------------------------------------------------

_3MF_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>
"""

_3MF_RELS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""


def to_3mf(mesh: Mesh) -> bytes:
    """Serialize mesh as a valid 3MF ZIP archive."""
    names = _unique_names(mesh.parts)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        '  <metadata name="Application">NodeLang</metadata>',
        '  <resources>',
    ]
    build_ids: list[int] = []
    obj_id = 1
    for part_name, part in zip(names, mesh.parts):
        if not part.vertices or not part.faces:
            continue
        lines.append(f'    <object id="{obj_id}" type="model" name="{xml_escape(part_name)}">')
        lines.append('      <mesh>')
        lines.append('        <vertices>')
        for x, y, z in part.vertices:
            lines.append(f'          <vertex x="{_fmt(x)}" y="{_fmt(y)}" z="{_fmt(z)}"/>')
        lines.append('        </vertices>')
        lines.append('        <triangles>')
        for face in part.faces:
            for i0, i1, i2 in triangulate_face(face):
                lines.append(f'          <triangle v1="{i0}" v2="{i1}" v3="{i2}"/>')
        lines.append('        </triangles>')
        lines.append('      </mesh>')
        lines.append('    </object>')
        build_ids.append(obj_id)
        obj_id += 1

    lines.append('  </resources>')
    lines.append('  <build>')
    for bid in build_ids:
        lines.append(f'    <item objectid="{bid}"/>')
    lines.append('  </build>')
    lines.append('</model>')
    model_xml = "\n".join(lines) + "\n"

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _3MF_CONTENT_TYPES)
        zf.writestr("_rels/.rels", _3MF_RELS)
        zf.writestr("3D/3dmodel.model", model_xml)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 7. COLLADA (.dae / .collada) - XML 1.4.1
# ---------------------------------------------------------------------------

def to_dae(mesh: Mesh) -> str:
    names = _unique_names(mesh.parts)
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">',
        '  <asset>',
        '    <contributor><authoring_tool>NodeLang</authoring_tool></contributor>',
        '    <unit name="meter" meter="1"/>',
        '    <up_axis>Y_UP</up_axis>',
        '  </asset>',
        '  <library_geometries>',
    ]
    node_entries: list[tuple[str, str]] = []
    for part_name, part in zip(names, mesh.parts):
        if not part.vertices or not part.faces:
            continue
        geom_id = f"{part_name}-mesh"
        pos_id = f"{part_name}-positions"
        pos_arr_id = f"{part_name}-positions-array"
        verts_id = f"{part_name}-vertices"

        coords: list[str] = []
        for x, y, z in part.vertices:
            coords.extend((_fmt(x), _fmt(y), _fmt(z)))

        vcounts = [str(len(f)) for f in part.faces if len(f) >= 3]
        p_indices: list[str] = []
        for f in part.faces:
            if len(f) >= 3:
                p_indices.extend(str(idx) for idx in f)

        lines.extend([
            f'    <geometry id="{xml_escape(geom_id)}" name="{xml_escape(part_name)}">',
            '      <mesh>',
            f'        <source id="{xml_escape(pos_id)}">',
            f'          <float_array id="{xml_escape(pos_arr_id)}" count="{len(coords)}">{" ".join(coords)}</float_array>',
            '          <technique_common>',
            f'            <accessor source="#{xml_escape(pos_arr_id)}" count="{len(part.vertices)}" stride="3">',
            '              <param name="X" type="float"/>',
            '              <param name="Y" type="float"/>',
            '              <param name="Z" type="float"/>',
            '            </accessor>',
            '          </technique_common>',
            '        </source>',
            f'        <vertices id="{xml_escape(verts_id)}">',
            f'          <input semantic="POSITION" source="#{xml_escape(pos_id)}"/>',
            '        </vertices>',
            f'        <polylist count="{len(vcounts)}">',
            f'          <input semantic="VERTEX" source="#{xml_escape(verts_id)}" offset="0"/>',
            f'          <vcount>{" ".join(vcounts)}</vcount>',
            f'          <p>{" ".join(p_indices)}</p>',
            '        </polylist>',
            '      </mesh>',
            '    </geometry>',
        ])
        node_entries.append((part_name, geom_id))

    lines.extend([
        '  </library_geometries>',
        '  <library_visual_scenes>',
        '    <visual_scene id="Scene" name="Scene">',
    ])
    for part_name, geom_id in node_entries:
        lines.extend([
            f'      <node id="{xml_escape(part_name)}" name="{xml_escape(part_name)}" type="NODE">',
            f'        <instance_geometry url="#{xml_escape(geom_id)}"/>',
            '      </node>',
        ])
    lines.extend([
        '    </visual_scene>',
        '  </library_visual_scenes>',
        '  <scene>',
        '    <instance_visual_scene url="#Scene"/>',
        '  </scene>',
        '</COLLADA>',
    ])
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 8. Universal Scene Description ASCII (.usda / .usd)
# ---------------------------------------------------------------------------

def to_usda(mesh: Mesh) -> str:
    names = _unique_names(mesh.parts)
    lines = [
        "#usda 1.0",
        "(",
        '    defaultPrim = "Scene"',
        "    metersPerUnit = 1",
        '    upAxis = "Y"',
        ")",
        "",
        'def Xform "Scene"',
        "{",
    ]
    for part_name, part in zip(names, mesh.parts):
        if not part.vertices or not part.faces:
            continue
        counts = [str(len(f)) for f in part.faces if len(f) >= 3]
        indices = [str(idx) for f in part.faces if len(f) >= 3 for idx in f]
        points = [f"({_fmt(x)}, {_fmt(y)}, {_fmt(z)})" for x, y, z in part.vertices]
        lines.extend([
            f'    def Mesh "{part_name}"',
            "    {",
            f"        int[] faceVertexCounts = [{', '.join(counts)}]",
            f"        int[] faceVertexIndices = [{', '.join(indices)}]",
            f"        point3f[] points = [{', '.join(points)}]",
        ])
        if part.color is not None:
            r, g, b = part.color
            lines.append(f"        color3f[] primvars:displayColor = [({_fmt(r)}, {_fmt(g)}, {_fmt(b)})]")
        lines.extend([
            '        uniform token subdivisionScheme = "none"',
            "    }",
        ])
    lines.append("}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 9. Geomview OFF (.off)
# ---------------------------------------------------------------------------

def to_off(mesh: Mesh) -> str:
    vertices, faces = flatten_mesh(mesh)
    lines = [
        "OFF",
        f"{len(vertices)} {len(faces)} 0",
    ]
    for x, y, z in vertices:
        lines.append(f"{_fmt(x)} {_fmt(y)} {_fmt(z)}")
    for face in faces:
        lines.append(f"{len(face)} " + " ".join(str(idx) for idx in face))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 10. X3D (.x3d) - XML 3.3 Interchange profile
# ---------------------------------------------------------------------------

def to_x3d(mesh: Mesh) -> str:
    names = _unique_names(mesh.parts)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<X3D profile="Interchange" version="3.3">',
        '  <head>',
        '    <meta name="generator" content="NodeLang"/>',
        '  </head>',
        '  <Scene>',
    ]
    for part_name, part in zip(names, mesh.parts):
        if not part.vertices or not part.faces:
            continue
        coord_idx: list[str] = []
        for f in part.faces:
            if len(f) >= 3:
                coord_idx.extend(str(idx) for idx in f)
                coord_idx.append("-1")
        points = [f"{_fmt(x)} {_fmt(y)} {_fmt(z)}" for x, y, z in part.vertices]
        lines.append(f'    <Shape DEF="{xml_escape(part_name)}">')
        if part.color is not None or part.material is not None:
            app_parts: list[str] = []
            if part.color is not None:
                r, g, b = part.color
                app_parts.append(f'<Material diffuseColor="{_fmt(r)} {_fmt(g)} {_fmt(b)}"/>')
            if part.material is not None:
                tex_url = xml_escape(part.material.replace("\\", "/"))
                app_parts.append(f'<ImageTexture url=\'"{tex_url}"\'/>')
            lines.append(f'      <Appearance>{"".join(app_parts)}</Appearance>')
        lines.extend([
            f'      <IndexedFaceSet coordIndex="{" ".join(coord_idx)}">',
            f'        <Coordinate point="{", ".join(points)}"/>',
            '      </IndexedFaceSet>',
            '    </Shape>',
        ])
    lines.extend([
        '  </Scene>',
        '</X3D>',
    ])
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 11. AutoCAD ASCII DXF (.dxf) - 3DFACE entities
# ---------------------------------------------------------------------------

def to_dxf(mesh: Mesh) -> str:
    lines = [
        "0", "SECTION",
        "2", "HEADER",
        "9", "$ACADVER",
        "1", "AC1009",
        "0", "ENDSEC",
        "0", "SECTION",
        "2", "ENTITIES",
    ]
    names = _unique_names(mesh.parts)
    for part_name, part in zip(names, mesh.parts):
        verts = part.vertices
        for face in part.faces:
            if len(face) == 4:
                quads = [(verts[face[0]], verts[face[1]], verts[face[2]], verts[face[3]])]
            else:
                quads = [(verts[i0], verts[i1], verts[i2], verts[i2]) for i0, i1, i2 in triangulate_face(face)]
            for q0, q1, q2, q3 in quads:
                lines.extend([
                    "0", "3DFACE",
                    "8", part_name,
                    "10", _fmt(q0[0]), "20", _fmt(q0[1]), "30", _fmt(q0[2]),
                    "11", _fmt(q1[0]), "21", _fmt(q1[1]), "31", _fmt(q1[2]),
                    "12", _fmt(q2[0]), "22", _fmt(q2[1]), "32", _fmt(q2[2]),
                    "13", _fmt(q3[0]), "23", _fmt(q3[1]), "33", _fmt(q3[2]),
                ])
    lines.extend([
        "0", "ENDSEC",
        "0", "EOF",
    ])
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 12. OpenSCAD (.scad) - polyhedron modules (CW outward winding)
# ---------------------------------------------------------------------------

def to_scad(mesh: Mesh) -> str:
    names = _unique_names(mesh.parts)
    lines = ["// Generated by NodeLang", ""]
    module_calls: list[str] = []
    for part_name, part in zip(names, mesh.parts):
        if not part.vertices or not part.faces:
            continue
        pts = [f"[{_fmt(x)}, {_fmt(y)}, {_fmt(z)}]" for x, y, z in part.vertices]
        # OpenSCAD expects clockwise face winding when viewed from outside
        faces = [f"[{', '.join(str(idx) for idx in reversed(f))}]" for f in part.faces if len(f) >= 3]
        lines.extend([
            f"module {part_name}() {{",
            "    polyhedron(",
            f"        points = [{', '.join(pts)}],",
            f"        faces = [{', '.join(faces)}]",
            "    );",
            "}",
            "",
        ])
        if part.color is not None:
            r, g, b = part.color
            module_calls.append(f"    color([{_fmt(r)}, {_fmt(g)}, {_fmt(b)}]) {part_name}();")
        else:
            module_calls.append(f"    {part_name}();")

    lines.append("union() {")
    lines.extend(module_calls)
    lines.append("}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 13. XYZ Point Cloud (.xyz / .pts)
# ---------------------------------------------------------------------------

def to_xyz(mesh: Mesh) -> str:
    lines: list[str] = []
    for part in mesh.parts:
        for x, y, z in part.vertices:
            lines.append(f"{_fmt(x)} {_fmt(y)} {_fmt(z)}")
    return "\n".join(lines) + ("\n" if lines else "")


# ---------------------------------------------------------------------------
# Format Registry & Dispatcher
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ExportFormat:
    key: str
    extensions: tuple[str, ...]
    description: str
    is_binary: bool
    exporter: Callable[[Mesh], bytes | str]


EXPORT_FORMATS: tuple[ExportFormat, ...] = (
    ExportFormat("obj", (".obj",), "Wavefront OBJ (multi-object ASCII)", False, to_obj),
    ExportFormat("glb", (".glb",), "glTF 2.0 Binary (Blender / Unity / Web)", True, to_glb),
    ExportFormat("gltf", (".gltf",), "glTF 2.0 JSON (embedded base64 buffer)", False, to_gltf),
    ExportFormat("stl", (".stl",), "STL Binary (3D printing default)", True, to_stl_binary),
    ExportFormat("stl_ascii", (), "STL ASCII (human-readable, use format: \"stl_ascii\")", False, to_stl_ascii),
    ExportFormat("ply", (".ply",), "PLY ASCII 1.0 (Stanford Polygon Format)", False, to_ply),
    ExportFormat("3mf", (".3mf",), "3MF (modern 3D printing ZIP/XML)", True, to_3mf),
    ExportFormat("dae", (".dae", ".collada"), "COLLADA 1.4.1 XML", False, to_dae),
    ExportFormat("usda", (".usda", ".usd"), "OpenUSD ASCII (#usda 1.0)", False, to_usda),
    ExportFormat("off", (".off",), "Geomview OFF ASCII", False, to_off),
    ExportFormat("x3d", (".x3d",), "X3D 3.3 Interchange XML", False, to_x3d),
    ExportFormat("dxf", (".dxf",), "AutoCAD ASCII DXF (3DFACE)", False, to_dxf),
    ExportFormat("scad", (".scad",), "OpenSCAD polyhedron script", False, to_scad),
    ExportFormat("xyz", (".xyz", ".pts"), "XYZ ASCII point cloud", False, to_xyz),
)

FORMAT_BY_KEY: dict[str, ExportFormat] = {fmt.key: fmt for fmt in EXPORT_FORMATS}
EXTENSION_TO_FORMAT: dict[str, ExportFormat] = {
    ext: fmt
    for fmt in EXPORT_FORMATS
    for ext in fmt.extensions
}


def supported_export_extensions() -> tuple[str, ...]:
    return tuple(sorted(EXTENSION_TO_FORMAT.keys()))


def resolve_export_format(filepath: str | Path, fmt: str | None = None) -> ExportFormat:
    if fmt is not None:
        key = fmt.strip().lower().lstrip(".")
        if key in FORMAT_BY_KEY:
            return FORMAT_BY_KEY[key]
        ext_match = EXTENSION_TO_FORMAT.get(f".{key}")
        if ext_match is not None:
            return ext_match
        allowed_keys = ", ".join(f.key for f in EXPORT_FORMATS)
        raise ValueError(f"Unsupported export format '{fmt}'. Supported formats: {allowed_keys}")

    ext = Path(filepath).suffix.lower()
    matched = EXTENSION_TO_FORMAT.get(ext)
    if matched is not None:
        return matched
    allowed_exts = ", ".join(supported_export_extensions())
    label = ext or "(no extension)"
    raise ValueError(f"Unsupported export file extension '{label}'. Supported: {allowed_exts}")


def export_mesh(
    mesh: Mesh,
    filepath: str | Path,
    *,
    fmt: str | None = None,
) -> tuple[Path, str]:
    """Export a Mesh using auto-detected extension or explicit format key."""
    spec = resolve_export_format(filepath, fmt=fmt)
    path = Path(filepath)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)

    if spec.key == "obj" and _has_materials_or_colors(mesh):
        mtl_name = f"{path.stem}.mtl"
        obj_text, mtl_text = to_obj_with_mtl(mesh, mtl_name, output_dir=path.parent)
        path.write_text(obj_text, encoding="utf-8", newline="\n")
        path.with_name(mtl_name).write_text(mtl_text, encoding="utf-8", newline="\n")
        return path, spec.key

    payload = spec.exporter(mesh)
    if spec.is_binary:
        assert isinstance(payload, (bytes, bytearray))
        path.write_bytes(payload)
    else:
        assert isinstance(payload, str)
        path.write_text(payload, encoding="utf-8", newline="\n")

    return path, spec.key
