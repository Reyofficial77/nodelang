"""Compile NodeLang (.node) files directly into Node Rust (.nodest v1) assets."""

from __future__ import annotations

import contextlib
import io
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from . import __version__
from .errors import NodeLangError
from .geometry import Mesh, MeshPart, merge_meshes
from .interpreter import Interpreter
from .lexer import tokenize
from .parser import parse

NODEST_VERSION = 1

SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        "node_modules",
        "target",
        "out",
        "__pycache__",
        ".venv",
        "venv",
        "dist",
        "build",
        ".nodelang",
        "editors",
        "tests",
    }
)


@dataclass
class MigrateSummary:
    compiled: list[tuple[Path, Path]] = field(default_factory=list)
    skipped: list[Path] = field(default_factory=list)
    failed: list[tuple[Path, str]] = field(default_factory=list)


def _compute_vertex_normals(
    vertices: tuple[tuple[float, float, float], ...],
    faces: tuple[tuple[int, ...], ...],
) -> list[list[float]]:
    accum: list[list[float]] = [[0.0, 0.0, 0.0] for _ in vertices]
    for face in faces:
        if len(face) < 3:
            continue
        p0 = vertices[face[0]]
        p1 = vertices[face[1]]
        p2 = vertices[face[2]]
        e1x, e1y, e1z = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        e2x, e2y, e2z = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx = e1y * e2z - e1z * e2y
        ny = e1z * e2x - e1x * e2z
        nz = e1x * e2y - e1y * e2x
        for idx in face:
            if 0 <= idx < len(accum):
                accum[idx][0] += nx
                accum[idx][1] += ny
                accum[idx][2] += nz

    normals: list[list[float]] = []
    for nx, ny, nz in accum:
        length = math.sqrt(nx * nx + ny * ny + nz * nz)
        if length > 1e-8:
            normals.append([nx / length, ny / length, nz / length])
        else:
            normals.append([0.0, 1.0, 0.0])
    return normals


def _compute_box_uvs(
    vertices: tuple[tuple[float, float, float], ...],
    normals: list[list[float]],
) -> list[list[float]]:
    if not vertices:
        return []
    xs = [v[0] for v in vertices]
    ys = [v[1] for v in vertices]
    zs = [v[2] for v in vertices]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    sx = max(max_x - min_x, 1e-5)
    sy = max(max_y - min_y, 1e-5)
    sz = max(max_z - min_z, 1e-5)

    uvs: list[list[float]] = []
    for (vx, vy, vz), (nx, ny, nz) in zip(vertices, normals):
        ax, ay, az = abs(nx), abs(ny), abs(nz)
        if ax >= ay and ax >= az:
            uvs.append([(vz - min_z) / sz, (vy - min_y) / sy])
        elif ay >= ax and ay >= az:
            uvs.append([(vx - min_x) / sx, (vz - min_z) / sz])
        else:
            uvs.append([(vx - min_x) / sx, (vy - min_y) / sy])
    return uvs


def _part_to_nodest_dict(part: MeshPart) -> dict:
    normals = _compute_vertex_normals(part.vertices, part.faces)
    uvs = _compute_box_uvs(part.vertices, normals)
    return {
        "name": part.name,
        "vertices": [[float(x), float(y), float(z)] for x, y, z in part.vertices],
        "faces": [[int(i) for i in face] for face in part.faces],
        "normals": normals,
        "uvs": uvs,
        "color": [float(c) for c in part.color] if part.color is not None else None,
        "material": part.material,
        "material_scale": [float(part.material_scale[0]), float(part.material_scale[1])],
        "skin": [],
    }


def mesh_to_nodest_dict(mesh: Mesh, *, source_file: str | None = None) -> dict:
    """Convert a NodeLang Mesh into a Node Rust `.nodest` v1 document dictionary."""
    return {
        "format": "nodest",
        "version": NODEST_VERSION,
        "metadata": {
            "generator": f"nodelang {__version__} (migrate rust)",
            "source_file": source_file,
            "source_format": "node",
        },
        "meshes": [_part_to_nodest_dict(p) for p in mesh.parts],
        "rigs": [],
        "animations": [],
        "films": [],
        "world": None,
    }


def export_nodest(mesh: Mesh, out_path: Path, *, source_file: str | None = None) -> Path:
    """Write a NodeLang Mesh to a `.nodest` v1 JSON file with LF line endings."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = mesh_to_nodest_dict(mesh, source_file=source_file)
    payload = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    out_path.write_text(payload, encoding="utf-8", newline="\n")
    return out_path


def _extract_mesh_from_interpreter(interp: Interpreter) -> Mesh | None:
    if interp.last_mesh is not None and interp.last_mesh.parts:
        return interp.last_mesh
    if interp.templates:
        return merge_meshes(list(interp.templates.values()))
    meshes: list[Mesh] = [
        val for val in interp.globals.values.values() if isinstance(val, Mesh) and val.parts
    ]
    if meshes:
        return merge_meshes(meshes)
    return None


def compile_node_to_nodest(
    node_path: Path,
    out_path: Path | None = None,
    *,
    base_dir: Path | None = None,
) -> tuple[Path | None, Mesh | None]:
    """Evaluate a `.node` file without side-effect exports and save a `.nodest` file."""
    source = node_path.read_text(encoding="utf-8")
    tokens = tokenize(source, filename=str(node_path))
    program = parse(tokens, source=source)

    effective_base = base_dir if base_dir is not None else node_path.resolve().parent
    interp = Interpreter(base_dir=effective_base, save_exports=False)
    with contextlib.redirect_stdout(io.StringIO()):
        interp.execute(program, source=source, filename=str(node_path))

    mesh = _extract_mesh_from_interpreter(interp)
    if mesh is None:
        return None, None

    target = out_path if out_path is not None else node_path.with_suffix(".nodest")
    saved = export_nodest(mesh, target, source_file=node_path.name)
    return saved, mesh


def _discover_node_files(root: Path) -> Iterable[Path]:
    for entry in sorted(root.rglob("*.node")):
        if not entry.is_file():
            continue
        rel_parts = entry.relative_to(root).parts[:-1]
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        yield entry


def migrate_to_rust(
    target: Path | None = None,
    *,
    out_dir: Path | None = None,
) -> MigrateSummary:
    """Compile a `.node` file or all `.node` files under a directory into `.nodest`."""
    summary = MigrateSummary()
    root = (target if target is not None else Path.cwd()).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Path not found: {root}")

    if root.is_file():
        if root.suffix.lower() != ".node":
            raise ValueError(f"Expected a .node file or directory, got: {root}")
        dest = (out_dir.resolve() / f"{root.stem}.nodest") if out_dir is not None else root.with_suffix(".nodest")
        try:
            saved, _ = compile_node_to_nodest(root, dest)
            if saved is None:
                summary.skipped.append(root)
            else:
                summary.compiled.append((root, saved))
        except (NodeLangError, ValueError, OSError) as exc:
            summary.failed.append((root, str(exc)))
        return summary

    for node_file in _discover_node_files(root):
        rel = node_file.relative_to(root)
        dest = (
            (out_dir.resolve() / rel.with_suffix(".nodest"))
            if out_dir is not None
            else node_file.with_suffix(".nodest")
        )
        try:
            saved, _ = compile_node_to_nodest(node_file, dest)
            if saved is None:
                summary.skipped.append(node_file)
            else:
                summary.compiled.append((node_file, saved))
        except (NodeLangError, ValueError, OSError) as exc:
            summary.failed.append((node_file, str(exc)))

    return summary
