"""Pure-Python native mesh importers for .obj (+ .mtl), .stl, .off, .ply, .glb, .gltf, and .3mf."""

from __future__ import annotations

import base64
import json
import struct
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

from .geometry import Face, Mesh, MeshPart, Vec3

IMPORT_EXTENSIONS: tuple[str, ...] = (".obj", ".stl", ".off", ".ply", ".glb", ".gltf", ".3mf")


def _linear_to_srgb(c: float) -> float:
    x = max(0.0, min(1.0, float(c)))
    return x * 12.92 if x <= 0.0031308 else 1.055 * (x ** (1.0 / 2.4)) - 0.055


def _load_mtl(mtl_path: Path) -> dict[str, Vec3]:
    materials: dict[str, Vec3] = {}
    if not mtl_path.is_file():
        return materials
    current: str | None = None
    for raw_line in mtl_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        tag = parts[0]
        if tag == "newmtl" and len(parts) >= 2:
            current = " ".join(parts[1:])
        elif tag == "Kd" and current is not None and len(parts) >= 4:
            try:
                materials[current] = (float(parts[1]), float(parts[2]), float(parts[3]))
            except ValueError:
                pass
    return materials


def load_obj(path: Path) -> Mesh:
    """Parse a Wavefront .obj file preserving object/group parts and optional .mtl colors."""
    text = path.read_text(encoding="utf-8", errors="replace")
    all_verts: list[Vec3] = []
    materials: dict[str, Vec3] = {}
    parts_raw: list[tuple[str, list[Face], Vec3 | None]] = []
    current_name = path.stem or "object"
    current_color: Vec3 | None = None
    current_faces: list[Face] = []

    def _flush() -> None:
        if current_faces:
            parts_raw.append((current_name, list(current_faces), current_color))
            current_faces.clear()

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        tokens = line.split()
        tag = tokens[0]
        if tag == "mtllib" and len(tokens) >= 2:
            mtl_name = " ".join(tokens[1:])
            materials.update(_load_mtl(path.parent / mtl_name))
        elif tag == "usemtl" and len(tokens) >= 2:
            mat_name = " ".join(tokens[1:])
            mat_color = materials.get(mat_name)
            if current_faces and mat_color != current_color:
                _flush()
            current_color = mat_color
        elif tag in ("o", "g"):
            _flush()
            current_name = " ".join(tokens[1:]) or path.stem or "object"
            current_color = None
        elif tag == "v" and len(tokens) >= 4:
            all_verts.append((float(tokens[1]), float(tokens[2]), float(tokens[3])))
        elif tag == "f" and len(tokens) >= 4:
            face_indices: list[int] = []
            for tok in tokens[1:]:
                idx_str = tok.split("/")[0]
                if not idx_str:
                    continue
                idx = int(idx_str)
                if idx < 0:
                    idx = len(all_verts) + idx
                else:
                    idx -= 1
                if idx < 0 or idx >= len(all_verts):
                    raise ValueError(f"OBJ face vertex index out of range in {path}: {tok}")
                face_indices.append(idx)
            if len(face_indices) >= 3:
                current_faces.append(tuple(face_indices))

    _flush()

    if not parts_raw:
        if all_verts:
            return Mesh((MeshPart(name=current_name, vertices=tuple(all_verts), faces=()),))
        return Mesh(())

    parts: list[MeshPart] = []
    for name, raw_faces, color in parts_raw:
        remap: dict[int, int] = {}
        local_verts: list[Vec3] = []
        local_faces: list[Face] = []
        for face in raw_faces:
            new_face: list[int] = []
            for g_idx in face:
                l_idx = remap.get(g_idx)
                if l_idx is None:
                    l_idx = len(local_verts)
                    remap[g_idx] = l_idx
                    local_verts.append(all_verts[g_idx])
                new_face.append(l_idx)
            local_faces.append(tuple(new_face))
        parts.append(MeshPart(name=name, vertices=tuple(local_verts), faces=tuple(local_faces), color=color))
    return Mesh(tuple(parts))


def _dedup_triangles(tris: list[tuple[Vec3, Vec3, Vec3]], name: str) -> Mesh:
    vert_map: dict[tuple[float, float, float], int] = {}
    verts: list[Vec3] = []
    faces: list[Face] = []

    def _intern(v: Vec3) -> int:
        key = (round(v[0], 6), round(v[1], 6), round(v[2], 6))
        idx = vert_map.get(key)
        if idx is None:
            idx = len(verts)
            vert_map[key] = idx
            verts.append(v)
        return idx

    for v0, v1, v2 in tris:
        faces.append((_intern(v0), _intern(v1), _intern(v2)))
    return Mesh((MeshPart(name=name, vertices=tuple(verts), faces=tuple(faces)),))


def load_stl(path: Path) -> Mesh:
    """Parse a Binary or ASCII STL file with automatic format detection."""
    data = path.read_bytes()
    name = path.stem or "stl_mesh"

    if len(data) >= 84:
        tri_count = struct.unpack_from("<I", data, 80)[0]
        if 84 + 50 * tri_count == len(data):
            tris: list[tuple[Vec3, Vec3, Vec3]] = []
            offset = 84
            for _ in range(tri_count):
                vals = struct.unpack_from("<12fH", data, offset)
                offset += 50
                v0 = (vals[3], vals[4], vals[5])
                v1 = (vals[6], vals[7], vals[8])
                v2 = (vals[9], vals[10], vals[11])
                tris.append((v0, v1, v2))
            return _dedup_triangles(tris, name)

    text = data.decode("utf-8", errors="replace")
    tris = []
    loop_verts: list[Vec3] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("vertex"):
            parts = line.split()
            if len(parts) >= 4:
                loop_verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
                if len(loop_verts) == 3:
                    tris.append((loop_verts[0], loop_verts[1], loop_verts[2]))
                    loop_verts.clear()
        elif line.startswith("endloop"):
            loop_verts.clear()

    if not tris:
        raise ValueError(f"Could not parse any triangles from STL file: {path}")
    return _dedup_triangles(tris, name)


def load_off(path: Path) -> Mesh:
    """Parse a Geomview OFF ASCII file."""
    raw_lines = [
        line.strip()
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
    ]
    lines = [line for line in raw_lines if line and not line.startswith("#")]
    if not lines:
        raise ValueError(f"Empty OFF file: {path}")

    first = lines[0]
    if not first.startswith("OFF"):
        raise ValueError(f"Invalid OFF header in {path}: {first!r}")

    rest = first[3:].strip()
    if rest:
        counts = rest.split()
        cursor = 1
    else:
        if len(lines) < 2:
            raise ValueError(f"Missing OFF counts line in {path}")
        counts = lines[1].split()
        cursor = 2

    if len(counts) < 2:
        raise ValueError(f"Invalid OFF counts line in {path}: {' '.join(counts)!r}")
    v_count = int(counts[0])
    f_count = int(counts[1])

    verts: list[Vec3] = []
    for _ in range(v_count):
        if cursor >= len(lines):
            raise ValueError(f"Unexpected EOF while reading OFF vertices in {path}")
        parts = lines[cursor].split()
        cursor += 1
        verts.append((float(parts[0]), float(parts[1]), float(parts[2])))

    faces: list[Face] = []
    for _ in range(f_count):
        if cursor >= len(lines):
            raise ValueError(f"Unexpected EOF while reading OFF faces in {path}")
        parts = lines[cursor].split()
        cursor += 1
        n = int(parts[0])
        indices = tuple(int(p) for p in parts[1 : 1 + n])
        if len(indices) >= 3:
            faces.append(indices)

    return Mesh((MeshPart(name=path.stem or "off_mesh", vertices=tuple(verts), faces=tuple(faces)),))


def load_ply(path: Path) -> Mesh:
    """Parse an ASCII PLY 1.0 file (including optional uchar RGB vertex colors)."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines or lines[0].strip() != "ply":
        raise ValueError(f"Invalid PLY header in {path}")

    fmt_line = ""
    v_count = 0
    f_count = 0
    current_element = ""
    vertex_props: list[str] = []
    header_end = -1

    for i, raw in enumerate(lines):
        line = raw.strip()
        if not line or line.startswith("comment"):
            continue
        if line.startswith("format "):
            fmt_line = line
        elif line.startswith("element "):
            parts = line.split()
            current_element = parts[1]
            if current_element == "vertex":
                v_count = int(parts[2])
            elif current_element == "face":
                f_count = int(parts[2])
        elif line.startswith("property ") and current_element == "vertex":
            parts = line.split()
            vertex_props.append(parts[-1])
        elif line == "end_header":
            header_end = i + 1
            break

    if header_end == -1:
        raise ValueError(f"Missing 'end_header' in PLY file: {path}")
    if "ascii" not in fmt_line:
        raise ValueError(f"Only ASCII PLY files are supported natively (got: {fmt_line!r})")

    ix = vertex_props.index("x") if "x" in vertex_props else 0
    iy = vertex_props.index("y") if "y" in vertex_props else 1
    iz = vertex_props.index("z") if "z" in vertex_props else 2
    has_rgb = all(ch in vertex_props for ch in ("red", "green", "blue"))
    ir = vertex_props.index("red") if has_rgb else -1
    ig = vertex_props.index("green") if has_rgb else -1
    ib = vertex_props.index("blue") if has_rgb else -1

    cursor = header_end
    verts: list[Vec3] = []
    first_color: Vec3 | None = None
    for _ in range(v_count):
        while cursor < len(lines) and not lines[cursor].strip():
            cursor += 1
        if cursor >= len(lines):
            raise ValueError(f"Unexpected EOF while reading PLY vertices in {path}")
        parts = lines[cursor].split()
        cursor += 1
        verts.append((float(parts[ix]), float(parts[iy]), float(parts[iz])))
        if has_rgb and first_color is None:
            first_color = (float(parts[ir]) / 255.0, float(parts[ig]) / 255.0, float(parts[ib]) / 255.0)

    faces: list[Face] = []
    for _ in range(f_count):
        while cursor < len(lines) and not lines[cursor].strip():
            cursor += 1
        if cursor >= len(lines):
            raise ValueError(f"Unexpected EOF while reading PLY faces in {path}")
        parts = lines[cursor].split()
        cursor += 1
        n = int(parts[0])
        indices = tuple(int(p) for p in parts[1 : 1 + n])
        if len(indices) >= 3:
            faces.append(indices)

    return Mesh((MeshPart(name=path.stem or "ply_mesh", vertices=tuple(verts), faces=tuple(faces), color=first_color),))


def _decode_gltf_accessor(gltf: dict[str, Any], buffers: list[bytes], acc_idx: int) -> list[Any]:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    buf = buffers[bv.get("buffer", 0)]
    base_offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride")
    count = acc["count"]
    comp_type = acc["componentType"]
    acc_type = acc["type"]

    fmt_map = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
    num_map = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
    code, comp_size = fmt_map[comp_type]
    comps = num_map[acc_type]
    step = stride if stride else comps * comp_size

    out: list[Any] = []
    for i in range(count):
        off = base_offset + i * step
        vals = struct.unpack_from(f"<{comps}{code}", buf, off)
        out.append(vals[0] if comps == 1 else vals)
    return out


def _parse_gltf_document(gltf: dict[str, Any], buffers: list[bytes], fallback_name: str) -> Mesh:
    materials = gltf.get("materials", [])
    parts: list[MeshPart] = []

    for m_idx, gm in enumerate(gltf.get("meshes", [])):
        mesh_name = gm.get("name") or f"{fallback_name}_{m_idx + 1}"
        primitives = gm.get("primitives", [])
        for p_idx, prim in enumerate(primitives):
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                continue
            raw_pos = _decode_gltf_accessor(gltf, buffers, attrs["POSITION"])
            verts: tuple[Vec3, ...] = tuple((float(v[0]), float(v[1]), float(v[2])) for v in raw_pos)

            if "indices" in prim:
                indices = _decode_gltf_accessor(gltf, buffers, prim["indices"])
            else:
                indices = list(range(len(verts)))

            faces: list[Face] = []
            for i in range(0, len(indices) - 2, 3):
                faces.append((int(indices[i]), int(indices[i + 1]), int(indices[i + 2])))

            color: Vec3 | None = None
            mat_idx = prim.get("material")
            if mat_idx is not None and 0 <= mat_idx < len(materials):
                pbr = materials[mat_idx].get("pbrMetallicRoughness", {})
                bcf = pbr.get("baseColorFactor")
                if bcf and len(bcf) >= 3:
                    color = (_linear_to_srgb(bcf[0]), _linear_to_srgb(bcf[1]), _linear_to_srgb(bcf[2]))

            part_name = mesh_name if len(primitives) == 1 else f"{mesh_name}_{p_idx + 1}"
            parts.append(MeshPart(name=part_name, vertices=verts, faces=tuple(faces), color=color))

    return Mesh(tuple(parts))


def load_gltf(path: Path) -> Mesh:
    """Parse a glTF 2.0 JSON file (embedded base64 or external relative .bin buffers)."""
    gltf = json.loads(path.read_text(encoding="utf-8"))
    buffers: list[bytes] = []
    for buf in gltf.get("buffers", []):
        uri = buf.get("uri", "")
        if uri.startswith("data:") and "," in uri:
            buffers.append(base64.b64decode(uri.split(",", 1)[1]))
        elif uri:
            buffers.append((path.parent / uri).read_bytes())
        else:
            buffers.append(b"")
    return _parse_gltf_document(gltf, buffers, path.stem or "gltf_mesh")


def load_glb(path: Path) -> Mesh:
    """Parse a binary glTF 2.0 (.glb) container."""
    data = path.read_bytes()
    if len(data) < 12:
        raise ValueError(f"Invalid GLB file (too short): {path}")
    magic, version, _ = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"Invalid GLB header in {path}")

    pos = 12
    gltf: dict[str, Any] | None = None
    bin_chunk = b""
    while pos + 8 <= len(data):
        chunk_len, chunk_type = struct.unpack_from("<II", data, pos)
        pos += 8
        chunk_data = data[pos : pos + chunk_len]
        pos += chunk_len
        if chunk_type == 0x4E4F534A:  # JSON
            gltf = json.loads(chunk_data.decode("utf-8"))
        elif chunk_type == 0x004E4942:  # BIN\0
            bin_chunk = chunk_data

    if gltf is None:
        raise ValueError(f"Missing JSON chunk in GLB file: {path}")
    return _parse_gltf_document(gltf, [bin_chunk], path.stem or "glb_mesh")


def load_3mf(path: Path) -> Mesh:
    """Parse a 3MF ZIP archive (3D/3dmodel.model)."""
    parts: list[MeshPart] = []
    with zipfile.ZipFile(path, "r") as zf:
        model_name = next((n for n in zf.namelist() if n.lower().endswith(".model")), None)
        if not model_name:
            raise ValueError(f"No .model XML found inside 3MF archive: {path}")
        xml_text = zf.read(model_name).decode("utf-8", errors="replace")

    root = ET.fromstring(xml_text)

    def _local_tag(el: ET.Element) -> str:
        return el.tag.split("}", 1)[-1] if "}" in el.tag else el.tag

    for idx, obj in enumerate(root.iter(), start=1):
        if _local_tag(obj) != "object":
            continue
        mesh_el = next((c for c in obj if _local_tag(c) == "mesh"), None)
        if mesh_el is None:
            continue
        verts_el = next((c for c in mesh_el if _local_tag(c) == "vertices"), None)
        tris_el = next((c for c in mesh_el if _local_tag(c) == "triangles"), None)
        if verts_el is None or tris_el is None:
            continue
        verts = tuple(
            (float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"]))
            for v in verts_el
            if _local_tag(v) == "vertex"
        )
        faces = tuple(
            (int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"]))
            for t in tris_el
            if _local_tag(t) == "triangle"
        )
        part_name = obj.attrib.get("name") or f"object_{idx}"
        parts.append(MeshPart(name=part_name, vertices=verts, faces=faces))

    return Mesh(tuple(parts))


def load_mesh(filepath: str | Path) -> Mesh:
    """Load a Mesh from a supported 3D file."""
    path = Path(filepath)
    if not path.is_file():
        raise FileNotFoundError(f"Mesh file not found: {path}")

    ext = path.suffix.lower()
    if ext == ".obj":
        return load_obj(path)
    if ext == ".stl":
        return load_stl(path)
    if ext == ".off":
        return load_off(path)
    if ext == ".ply":
        return load_ply(path)
    if ext == ".glb":
        return load_glb(path)
    if ext == ".gltf":
        return load_gltf(path)
    if ext == ".3mf":
        return load_3mf(path)

    allowed = ", ".join(IMPORT_EXTENSIONS)
    raise ValueError(f"Unsupported import extension '{ext}'. Supported: {allowed}")
