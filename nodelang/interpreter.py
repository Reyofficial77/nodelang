"""Tree-walking interpreter and standard library for NodeLang."""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .ast_nodes import (
    AssignStmt,
    BinaryExpr,
    BlockStmt,
    CallExpr,
    Expr,
    ExprStmt,
    FnStmt,
    ForStmt,
    IdentExpr,
    IfStmt,
    IndexExpr,
    LetStmt,
    ListExpr,
    LiteralExpr,
    PipeExpr,
    Program,
    RangeExpr,
    ReturnStmt,
    Stmt,
    UnaryExpr,
)
from .cloner import AREA_TYPES, materialize_clones
from .errors import EvalError, Span
from .exporters import export_mesh
from .geometry import (
    Mesh,
    color_mesh,
    make_cone,
    make_cube,
    make_cylinder,
    make_plane,
    make_pyramid,
    make_sphere,
    material_mesh,
    merge_meshes,
    parse_color,
    rename_mesh,
    transform_move,
    transform_rotate,
    transform_scale,
)
from .importers import load_mesh


def _is_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _is_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def _is_truthy(val: Any) -> bool:
    if val is None or val is False:
        return False
    if _is_number(val):
        return val != 0
    if isinstance(val, (str, list)):
        return len(val) > 0
    return True


def _format_value(val: Any) -> str:
    if val is None:
        return "null"
    if val is True:
        return "true"
    if val is False:
        return "false"
    if isinstance(val, Mesh):
        return f"<Mesh parts={val.part_count} vertices={val.vertex_count} faces={val.face_count}>"
    if isinstance(val, list):
        return "[" + ", ".join(_format_value(x) for x in val) + "]"
    if isinstance(val, UserFunction):
        return f"<fn {val.stmt.name}>"
    if isinstance(val, BuiltinFunction):
        return f"<builtin {val.name}>"
    return str(val)


def _bind_args(
    name: str,
    spec: list[tuple[str, Any]],
    pos_args: list[Any],
    kw_args: dict[str, Any],
    span: Span | None,
    source: str | None,
) -> dict[str, Any]:
    """Bind positional and named arguments to a fixed parameter spec."""
    bound: dict[str, Any] = {}
    param_names = [p for p, _ in spec]

    if len(pos_args) > len(spec):
        raise EvalError(
            f"{name}() expects at most {len(spec)} positional argument(s), got {len(pos_args)}",
            span,
            source,
        )

    for (p_name, _), val in zip(spec, pos_args):
        bound[p_name] = val

    for k, v in kw_args.items():
        if k not in param_names:
            allowed = ", ".join(param_names)
            raise EvalError(
                f"{name}() got unexpected named argument '{k}' (expected: {allowed})",
                span,
                source,
            )
        if k in bound:
            raise EvalError(
                f"{name}() received multiple values for argument '{k}'",
                span,
                source,
            )
        bound[k] = v

    for p_name, default in spec:
        if p_name not in bound:
            bound[p_name] = default

    return bound


class Environment:
    """Lexical variable scope."""

    def __init__(self, parent: Environment | None = None) -> None:
        self.values: dict[str, Any] = {}
        self.parent = parent

    def define(self, name: str, value: Any) -> None:
        self.values[name] = value

    def assign(self, name: str, value: Any, span: Span | None, source: str | None) -> None:
        if name in self.values:
            self.values[name] = value
            return
        if self.parent is not None:
            self.parent.assign(name, value, span, source)
            return
        raise EvalError(f"Undefined variable '{name}' (use 'let {name} = ...' to declare it)", span, source)

    def get(self, name: str, span: Span | None, source: str | None) -> Any:
        if name in self.values:
            return self.values[name]
        if self.parent is not None:
            return self.parent.get(name, span, source)
        raise EvalError(f"Undefined identifier '{name}'", span, source)


class ReturnSignal(Exception):
    """Control-flow exception used to return from a UserFunction."""

    def __init__(self, value: Any) -> None:
        super().__init__("return")
        self.value = value


@dataclass
class UserFunction:
    stmt: FnStmt
    closure: Environment


@dataclass
class BuiltinFunction:
    name: str
    fn: Callable[[list[Any], dict[str, Any], Span | None], Any]


class Interpreter:
    """Evaluates NodeLang ASTs using lexical scoping and immutable meshes."""

    def __init__(
        self,
        base_dir: Path | None = None,
        *,
        save_exports: bool = True,
        import_stack: set[Path] | None = None,
    ) -> None:
        self.base_dir = Path(base_dir) if base_dir is not None else Path.cwd()
        self.script_dir = self.base_dir
        self.source: str | None = None
        self.filename: str = "<stdin>"
        self.exported_files: list[Path] = []
        self.save_exports = save_exports
        self.is_public: bool = False
        self.templates: dict[str, Mesh] = {}
        self.default_template_name: str | None = None
        self.last_mesh: Mesh | None = None
        self._import_stack: set[Path] = import_stack if import_stack is not None else set()
        self.globals = Environment()
        self.env = self.globals
        self._register_builtins()

    def _err(self, message: str, span: Span | None = None) -> EvalError:
        return EvalError(message, span, source=self.source)

    def _require_number(self, val: Any, label: str, span: Span | None) -> float:
        if not _is_number(val):
            raise self._err(f"{label} must be a number, got {type(val).__name__}", span)
        return float(val)

    def _require_int(self, val: Any, label: str, span: Span | None) -> int:
        if not _is_int(val):
            raise self._err(f"{label} must be an integer, got {type(val).__name__}", span)
        return int(val)

    def _require_mesh(self, val: Any, fn_name: str, span: Span | None) -> Mesh:
        if not isinstance(val, Mesh):
            raise self._err(f"{fn_name}() expects a Mesh, got {_format_value(val)}", span)
        return val

    def _flatten_meshes(self, items: list[Any], fn_name: str, span: Span | None) -> list[Mesh]:
        result: list[Mesh] = []
        for item in items:
            if isinstance(item, Mesh):
                result.append(item)
            elif isinstance(item, list):
                result.extend(self._flatten_meshes(item, fn_name, span))
            else:
                raise self._err(
                    f"{fn_name}() expects Mesh objects or lists of Mesh objects, got {_format_value(item)}",
                    span,
                )
        return result

    def _register_builtins(self) -> None:
        def add(name: str, fn: Callable[[list[Any], dict[str, Any], Span | None], Any]) -> None:
            self.globals.define(name, BuiltinFunction(name, fn))

        # Constants
        self.globals.define("PI", math.pi)
        self.globals.define("pi", math.pi)
        self.globals.define("TAU", math.tau)
        # Area layout constants (so both area(expand) and area("expand") work)
        for area_name in AREA_TYPES:
            self.globals.define(area_name, area_name)

        # ---- 3D Primitives ----
        def builtin_cube(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            if len(pos) == 1 and not any(k in kw for k in ("width", "height", "depth")):
                size = self._require_number(pos[0], "cube size", span)
                if "size" in kw:
                    raise self._err("cube() received multiple values for 'size'", span)
                return self._safe_geom(span, make_cube, size, size, size)
            if len(pos) == 3 and "size" not in kw:
                w = self._require_number(pos[0], "cube width", span)
                h = self._require_number(pos[1], "cube height", span)
                d = self._require_number(pos[2], "cube depth", span)
                if kw:
                    raise self._err("cube() got unexpected named arguments with 3 positional arguments", span)
                return self._safe_geom(span, make_cube, w, h, d)
            if len(pos) == 0:
                allowed = {"size", "width", "height", "depth"}
                unknown = set(kw) - allowed
                if unknown:
                    raise self._err(f"cube() got unexpected named argument(s): {', '.join(sorted(unknown))}", span)
                base = self._require_number(kw["size"], "cube size", span) if "size" in kw else 1.0
                w = self._require_number(kw["width"], "cube width", span) if "width" in kw else base
                h = self._require_number(kw["height"], "cube height", span) if "height" in kw else base
                d = self._require_number(kw["depth"], "cube depth", span) if "depth" in kw else base
                return self._safe_geom(span, make_cube, w, h, d)
            raise self._err("cube() accepts either (size), (width, height, depth), or named size/width/height/depth", span)

        def builtin_sphere(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("sphere", [("radius", 1.0), ("segments", 16), ("rings", 12)], pos, kw, span, self.source)
            r = self._require_number(args["radius"], "sphere radius", span)
            segs = self._require_int(args["segments"], "sphere segments", span)
            rings = self._require_int(args["rings"], "sphere rings", span)
            return self._safe_geom(span, make_sphere, r, segs, rings)

        def builtin_cylinder(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args(
                "cylinder",
                [("radius", 1.0), ("height", 2.0), ("segments", 24), ("radius_top", None)],
                pos, kw, span, self.source,
            )
            r = self._require_number(args["radius"], "cylinder radius", span)
            h = self._require_number(args["height"], "cylinder height", span)
            segs = self._require_int(args["segments"], "cylinder segments", span)
            r_top = None if args["radius_top"] is None else self._require_number(args["radius_top"], "cylinder radius_top", span)
            return self._safe_geom(span, make_cylinder, r, h, segs, r_top)

        def builtin_cone(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("cone", [("radius", 1.0), ("height", 2.0), ("segments", 24)], pos, kw, span, self.source)
            r = self._require_number(args["radius"], "cone radius", span)
            h = self._require_number(args["height"], "cone height", span)
            segs = self._require_int(args["segments"], "cone segments", span)
            return self._safe_geom(span, make_cone, r, h, segs)

        def builtin_pyramid(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("pyramid", [("base", 1.0), ("height", 1.0), ("sides", 4)], pos, kw, span, self.source)
            base = self._require_number(args["base"], "pyramid base", span)
            h = self._require_number(args["height"], "pyramid height", span)
            sides = self._require_int(args["sides"], "pyramid sides", span)
            return self._safe_geom(span, make_pyramid, base, h, sides)

        def builtin_plane(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("plane", [("width", 1.0), ("depth", 1.0), ("subdivisions", 1)], pos, kw, span, self.source)
            w = self._require_number(args["width"], "plane width", span)
            d = self._require_number(args["depth"], "plane depth", span)
            sub = self._require_int(args["subdivisions"], "plane subdivisions", span)
            return self._safe_geom(span, make_plane, w, d, sub)

        # ---- 3D Transforms & Scene ----
        def builtin_move(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("move", [("mesh", None), ("x", 0.0), ("y", 0.0), ("z", 0.0)], pos, kw, span, self.source)
            mesh = self._require_mesh(args["mesh"], "move", span)
            x = self._require_number(args["x"], "move x", span)
            y = self._require_number(args["y"], "move y", span)
            z = self._require_number(args["z"], "move z", span)
            return transform_move(mesh, x, y, z)

        def builtin_rotate(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("rotate", [("mesh", None), ("x", 0.0), ("y", 0.0), ("z", 0.0)], pos, kw, span, self.source)
            mesh = self._require_mesh(args["mesh"], "rotate", span)
            x = self._require_number(args["x"], "rotate x", span)
            y = self._require_number(args["y"], "rotate y", span)
            z = self._require_number(args["z"], "rotate z", span)
            return transform_rotate(mesh, x, y, z)

        def builtin_scale(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("scale", [("mesh", None), ("x", 1.0), ("y", None), ("z", None)], pos, kw, span, self.source)
            mesh = self._require_mesh(args["mesh"], "scale", span)
            sx = self._require_number(args["x"], "scale x", span)
            if args["y"] is None and args["z"] is None:
                sy = sz = sx
            else:
                sy = 1.0 if args["y"] is None else self._require_number(args["y"], "scale y", span)
                sz = 1.0 if args["z"] is None else self._require_number(args["z"], "scale z", span)
            return transform_scale(mesh, sx, sy, sz)

        def builtin_name(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("name", [("mesh", None), ("label", "")], pos, kw, span, self.source)
            mesh = self._require_mesh(args["mesh"], "name", span)
            if not isinstance(args["label"], str):
                raise self._err("name() label must be a string", span)
            return rename_mesh(mesh, args["label"])

        def builtin_color(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            if not pos and "mesh" not in kw:
                raise self._err("color() expects a Mesh as the first argument", span)
            if pos:
                mesh = self._require_mesh(pos[0], "color", span)
                rest = pos[1:]
            else:
                mesh = self._require_mesh(kw["mesh"], "color", span)
                rest = []
                kw = {k: v for k, v in kw.items() if k != "mesh"}

            try:
                if len(rest) == 1 and not kw:
                    if isinstance(rest[0], str):
                        rgb = parse_color(rest[0])
                    else:
                        raise self._err("color() single color argument must be a hex or named color string", span)
                elif len(rest) == 3 and not kw:
                    r = self._require_number(rest[0], "color r", span)
                    g = self._require_number(rest[1], "color g", span)
                    b = self._require_number(rest[2], "color b", span)
                    rgb = parse_color((r, g, b))
                elif not rest and "hex" in kw and len(kw) == 1:
                    if not isinstance(kw["hex"], str):
                        raise self._err("color() hex must be a string", span)
                    rgb = parse_color(kw["hex"])
                elif not rest and set(kw.keys()) == {"r", "g", "b"}:
                    r = self._require_number(kw["r"], "color r", span)
                    g = self._require_number(kw["g"], "color g", span)
                    b = self._require_number(kw["b"], "color b", span)
                    rgb = parse_color((r, g, b))
                else:
                    raise self._err(
                        'color() accepts (mesh, "#RRGGBB"), (mesh, "name"), or (mesh, r, g, b)',
                        span,
                    )
            except ValueError as exc:
                raise self._err(str(exc), span) from exc

            return color_mesh(mesh, rgb)

        def builtin_material(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args(
                "material",
                [("mesh", None), ("path", None), ("scale", 1.0), ("repeat_x", None), ("repeat_y", None)],
                pos, kw, span, self.source,
            )
            mesh = self._require_mesh(args["mesh"], "material", span)
            raw_path = args["path"]
            if not isinstance(raw_path, str) or not raw_path.strip():
                raise self._err("material() path must be a non-empty image file path string", span)

            allowed_exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
            norm_path = raw_path.replace("\\", "/") if os.name != "nt" else raw_path
            candidate = Path(norm_path)
            if candidate.suffix.lower() not in allowed_exts:
                raise self._err(
                    f"material() unsupported image extension '{candidate.suffix or '(none)'}'. "
                    f"Supported: {', '.join(sorted(allowed_exts))}",
                    span,
                )

            resolved: Path | None = None
            if candidate.is_absolute():
                if candidate.is_file():
                    resolved = candidate.resolve()
            else:
                for root in (self.script_dir, self.base_dir, Path.cwd()):
                    p = (root / candidate)
                    if p.is_file():
                        resolved = p.resolve()
                        break

            if resolved is None:
                raise self._err(f"material() image file not found: {raw_path}", span)

            base_scale = self._require_number(args["scale"], "material scale", span)
            rx = base_scale if args["repeat_x"] is None else self._require_number(args["repeat_x"], "material repeat_x", span)
            ry = base_scale if args["repeat_y"] is None else self._require_number(args["repeat_y"], "material repeat_y", span)
            return self._safe_geom(span, material_mesh, mesh, str(resolved), rx, ry)

        def builtin_merge(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            if kw:
                raise self._err("merge() does not accept named arguments", span)
            meshes = self._flatten_meshes(pos, "merge", span)
            return merge_meshes(meshes)

        def builtin_group(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            if kw:
                raise self._err("group() does not accept named arguments", span)
            if not pos or not isinstance(pos[0], str):
                raise self._err("group() expects a string label as the first argument", span)
            label = pos[0]
            meshes = self._flatten_meshes(pos[1:], "group", span)
            return rename_mesh(merge_meshes(meshes), label)

        def builtin_export(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args(
                "export",
                [("target", None), ("filename", "output.obj"), ("format", None)],
                pos, kw, span, self.source,
            )
            target = args["target"]
            if isinstance(target, Mesh):
                mesh = target
            elif isinstance(target, list):
                mesh = merge_meshes(self._flatten_meshes(target, "export", span))
            else:
                raise self._err(f"export() expects a Mesh or list of Meshes, got {_format_value(target)}", span)
            filename = args["filename"]
            if not isinstance(filename, str) or not filename.strip():
                raise self._err("export() filename must be a non-empty string", span)
            fmt = args["format"]
            if fmt is not None and not isinstance(fmt, str):
                raise self._err("export() format must be a string", span)
            normalized = filename.replace("\\", "/") if os.name != "nt" else filename
            out_path = Path(normalized)
            if not out_path.is_absolute():
                out_path = self.base_dir / out_path
            try:
                if self.save_exports:
                    saved, fmt_key = export_mesh(mesh, out_path, fmt=fmt)
                    self.exported_files.append(saved)
                    print(
                        f"Exported {filename} [{fmt_key.upper()}] ({mesh.part_count} objects, "
                        f"{mesh.vertex_count} vertices, {mesh.face_count} faces)"
                    )
                else:
                    from .exporters import resolve_export_format
                    spec = resolve_export_format(out_path, fmt=fmt)
                    print(
                        f"Preview {filename} [{spec.key.upper()}] ({mesh.part_count} objects, "
                        f"{mesh.vertex_count} vertices, {mesh.face_count} faces)"
                    )
            except ValueError as exc:
                raise self._err(str(exc), span) from exc
            self.last_mesh = mesh
            return mesh

        def builtin_template(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            if kw:
                raise self._err("template() does not accept named arguments", span)
            if not pos:
                raise self._err("template() expects at least one Mesh (or a name followed by Meshes)", span)
            if isinstance(pos[0], str):
                tpl_name = pos[0].strip()
                if not tpl_name:
                    raise self._err("template() name cannot be empty", span)
                items = pos[1:]
            else:
                stem = Path(self.filename).stem if self.filename not in ("<stdin>", "<repl>") else "default"
                tpl_name = stem or "default"
                items = pos
            meshes = self._flatten_meshes(items, "template", span)
            if not meshes:
                raise self._err("template() expects at least one Mesh item", span)
            combined = merge_meshes(meshes)
            self.templates[tpl_name] = combined
            if self.default_template_name is None or not isinstance(pos[0], str):
                self.default_template_name = tpl_name
            self.last_mesh = combined
            return combined

        def builtin_pub(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Any:
            if kw:
                raise self._err("pub() does not accept named arguments", span)
            if len(pos) == 1:
                if isinstance(pos[0], Mesh):
                    self.is_public = True
                    return pos[0]
                if isinstance(pos[0], bool):
                    self.is_public = pos[0]
                    return pos[0]
                raise self._err("pub() expects True/False or a Mesh", span)
            if len(pos) == 2 and isinstance(pos[0], Mesh):
                if not isinstance(pos[1], bool):
                    raise self._err("pub() flag must be True or False", span)
                self.is_public = pos[1]
                return pos[0]
            if len(pos) == 0:
                self.is_public = True
                return True
            raise self._err("pub() expects (True|False) or (mesh, True|False)", span)

        def _resolve_template_path(raw_name: str, span: Span | None) -> Path:
            clean = raw_name.strip().replace("\\", "/") if os.name != "nt" else raw_name.strip()
            p = Path(clean)
            candidates: list[Path] = []
            if p.is_absolute():
                candidates.append(p)
                if p.suffix.lower() != ".node":
                    candidates.append(p.with_suffix(".node"))
            else:
                has_ext = p.suffix.lower() == ".node"
                rel_node = p if has_ext else Path(f"{clean}.node")
                for root in (self.script_dir, self.base_dir):
                    candidates.append(root / rel_node)
                    candidates.append(root / "templates" / rel_node)
                    if not has_ext:
                        candidates.append(root / ".nodelang" / "templates" / rel_node)
            for cand in candidates:
                if cand.is_file():
                    return cand.resolve()
            searched = ", ".join(str(c) for c in candidates[:4])
            raise self._err(f"Template '{raw_name}' not found (searched: {searched})", span)

        def builtin_import(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("import", [("name", None), ("template_name", None)], pos, kw, span, self.source)
            raw_name = args["name"]
            if not isinstance(raw_name, str) or not raw_name.strip():
                raise self._err("import() expects a template name or path string", span)
            sub_name = args["template_name"]
            # Support "file:template_name" shorthand (avoid splitting Windows drive like "C:\...")
            if sub_name is None and ":" in raw_name:
                left, right = raw_name.rsplit(":", 1)
                if left and right and len(left) > 1:
                    raw_name, sub_name = left, right

            target_path = _resolve_template_path(raw_name, span)
            if target_path in self._import_stack:
                raise self._err(f"Circular import detected for '{target_path.name}'", span)

            from .lexer import tokenize
            from .parser import parse

            src = target_path.read_text(encoding="utf-8")
            tokens = tokenize(src, filename=str(target_path))
            program = parse(tokens, source=src)

            child_stack = set(self._import_stack)
            child_stack.add(target_path)
            child = Interpreter(
                base_dir=self.base_dir,
                save_exports=False,
                import_stack=child_stack,
            )
            child.execute(program, source=src, filename=str(target_path))

            if not child.is_public:
                raise self._err(
                    f"Template '{raw_name}' is not published. Add pub(True) in '{target_path.name}' to allow import().",
                    span,
                )

            if sub_name is not None:
                if not isinstance(sub_name, str) or sub_name not in child.templates:
                    avail = ", ".join(sorted(child.templates)) or "(none)"
                    raise self._err(
                        f"Template '{sub_name}' not found in '{target_path.name}' (available: {avail})",
                        span,
                    )
                mesh = child.templates[sub_name]
            elif child.default_template_name is not None:
                mesh = child.templates[child.default_template_name]
            elif child.templates:
                mesh = next(iter(child.templates.values()))
            elif child.last_mesh is not None:
                mesh = child.last_mesh
            else:
                raise self._err(
                    f"'{target_path.name}' is published but defines no template() or Mesh",
                    span,
                )
            self.last_mesh = mesh
            return mesh

        def builtin_clone(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            if not pos:
                raise self._err("clone() expects a Mesh or list of Meshes as the first argument", span)
            target = pos[0]
            if isinstance(target, Mesh):
                source = target.clone_spec.source if target.clone_spec is not None else target
            elif isinstance(target, list):
                source = merge_meshes(self._flatten_meshes(target, "clone", span))
            else:
                raise self._err(f"clone() expects a Mesh or list of Meshes, got {_format_value(target)}", span)

            n = 1
            area_name = "expand"
            extra = dict(kw)
            if len(pos) >= 2:
                n = self._require_int(pos[1], "clone count", span)
            elif "count" in extra:
                n = self._require_int(extra.pop("count"), "clone count", span)
            if len(pos) >= 3:
                if not isinstance(pos[2], str):
                    raise self._err("clone() area must be an area name or string", span)
                area_name = pos[2]
            elif "area" in extra:
                area_val = extra.pop("area")
                if not isinstance(area_val, str):
                    raise self._err("clone() area must be an area name or string", span)
                area_name = area_val
            if len(pos) > 3:
                raise self._err("clone() accepts at most 3 positional arguments (object, count, area)", span)

            try:
                result = materialize_clones(source, n, area_name, **extra)
            except (ValueError, TypeError) as exc:
                raise self._err(str(exc), span) from exc
            self.last_mesh = result
            return result

        def builtin_count(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("count", [("mesh", None), ("n", 1)], pos, kw, span, self.source)
            mesh = self._require_mesh(args["mesh"], "count", span)
            n = self._require_int(args["n"], "count n", span)
            if mesh.clone_spec is not None:
                source = mesh.clone_spec.source
                area_name = mesh.clone_spec.area
                opts = dict(mesh.clone_spec.options)
            else:
                source = mesh
                area_name = "expand"
                opts = {}
            try:
                result = materialize_clones(source, n, area_name, **opts)
            except ValueError as exc:
                raise self._err(str(exc), span) from exc
            self.last_mesh = result
            return result

        def builtin_area(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            if not pos:
                raise self._err("area() expects a Mesh and an area type (e.g. area(expand))", span)
            mesh = self._require_mesh(pos[0], "area", span)
            kind = pos[1] if len(pos) >= 2 else kw.pop("type", kw.pop("kind", "expand"))
            if len(pos) > 2:
                raise self._err("area() accepts at most 2 positional arguments (mesh, type)", span)
            if not isinstance(kind, str):
                raise self._err("area() type must be an area name (e.g. expand, grid, circle)", span)
            if mesh.clone_spec is not None:
                source = mesh.clone_spec.source
                n = mesh.clone_spec.count
                opts = dict(mesh.clone_spec.options)
            else:
                source = mesh
                n = 1
                opts = {}
            opts.update(kw)
            try:
                result = materialize_clones(source, n, kind, **opts)
            except (ValueError, TypeError) as exc:
                raise self._err(str(exc), span) from exc
            self.last_mesh = result
            return result

        def builtin_load(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("load", [("filename", None)], pos, kw, span, self.source)
            filename = args["filename"]
            if not isinstance(filename, str) or not filename.strip():
                raise self._err("load() expects a non-empty filename string", span)
            normalized = filename.replace("\\", "/") if os.name != "nt" else filename
            in_path = Path(normalized)
            if not in_path.is_absolute():
                in_path = self.base_dir / in_path
            try:
                return load_mesh(in_path)
            except (FileNotFoundError, ValueError) as exc:
                raise self._err(str(exc), span) from exc

        def builtin_info(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Mesh:
            args = _bind_args("info", [("mesh", None)], pos, kw, span, self.source)
            mesh = self._require_mesh(args["mesh"], "info", span)
            mn, mx = mesh.bounds()
            print(
                f"Mesh: {mesh.part_count} objects, {mesh.vertex_count} vertices, "
                f"{mesh.face_count} faces, bounds=({mn}, {mx})"
            )
            return mesh

        # ---- Math ----
        def math_unary(name: str, fn: Callable[[float], Any]) -> None:
            def _wrapper(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Any:
                if kw or len(pos) != 1:
                    raise self._err(f"{name}() expects exactly 1 numeric argument", span)
                return fn(self._require_number(pos[0], f"{name}() argument", span))
            add(name, _wrapper)

        math_unary("sin", math.sin)
        math_unary("cos", math.cos)
        math_unary("tan", math.tan)
        math_unary("sqrt", math.sqrt)
        math_unary("abs", abs)
        math_unary("floor", math.floor)
        math_unary("ceil", math.ceil)
        math_unary("rad", math.radians)
        math_unary("deg", math.degrees)

        def builtin_round(pos: list[Any], kw: dict[str, Any], span: Span | None) -> int | float:
            if kw or len(pos) not in (1, 2):
                raise self._err("round() expects 1 or 2 arguments", span)
            val = self._require_number(pos[0], "round() value", span)
            if len(pos) == 1:
                return round(val)
            digits = self._require_int(pos[1], "round() digits", span)
            return round(val, digits)

        def builtin_pow(pos: list[Any], kw: dict[str, Any], span: Span | None) -> float:
            if kw or len(pos) != 2:
                raise self._err("pow() expects 2 numeric arguments", span)
            return math.pow(
                self._require_number(pos[0], "pow() base", span),
                self._require_number(pos[1], "pow() exponent", span),
            )

        def builtin_min(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Any:
            if kw or not pos:
                raise self._err("min() expects at least 1 argument", span)
            return min(pos)

        def builtin_max(pos: list[Any], kw: dict[str, Any], span: Span | None) -> Any:
            if kw or not pos:
                raise self._err("max() expects at least 1 argument", span)
            return max(pos)

        # ---- Utilities ----
        def builtin_print(pos: list[Any], kw: dict[str, Any], span: Span | None) -> None:
            if kw:
                raise self._err("print() does not accept named arguments", span)
            print(" ".join(_format_value(x) for x in pos))
            return None

        def builtin_str(pos: list[Any], kw: dict[str, Any], span: Span | None) -> str:
            if kw or len(pos) != 1:
                raise self._err("str() expects 1 argument", span)
            return _format_value(pos[0])

        def builtin_int(pos: list[Any], kw: dict[str, Any], span: Span | None) -> int:
            if kw or len(pos) != 1:
                raise self._err("int() expects 1 argument", span)
            try:
                return int(pos[0])
            except (ValueError, TypeError) as exc:
                raise self._err(f"Cannot convert {_format_value(pos[0])} to int", span) from exc

        def builtin_float(pos: list[Any], kw: dict[str, Any], span: Span | None) -> float:
            if kw or len(pos) != 1:
                raise self._err("float() expects 1 argument", span)
            try:
                return float(pos[0])
            except (ValueError, TypeError) as exc:
                raise self._err(f"Cannot convert {_format_value(pos[0])} to float", span) from exc

        def builtin_len(pos: list[Any], kw: dict[str, Any], span: Span | None) -> int:
            if kw or len(pos) != 1:
                raise self._err("len() expects 1 argument", span)
            val = pos[0]
            if isinstance(val, (str, list)):
                return len(val)
            if isinstance(val, Mesh):
                return val.part_count
            raise self._err(f"len() does not support {type(val).__name__}", span)

        def builtin_push(pos: list[Any], kw: dict[str, Any], span: Span | None) -> list[Any]:
            if kw or len(pos) != 2:
                raise self._err("push() expects (list, item)", span)
            if not isinstance(pos[0], list):
                raise self._err("push() expects a list as the first argument", span)
            pos[0].append(pos[1])
            return pos[0]

        def builtin_range(pos: list[Any], kw: dict[str, Any], span: Span | None) -> list[int]:
            if kw or len(pos) not in (1, 2, 3):
                raise self._err("range() expects 1, 2, or 3 integer arguments", span)
            nums = [self._require_int(x, "range() argument", span) for x in pos]
            try:
                return list(range(*nums))
            except ValueError as exc:
                raise self._err(str(exc), span) from exc

        add("cube", builtin_cube)
        add("sphere", builtin_sphere)
        add("cylinder", builtin_cylinder)
        add("cone", builtin_cone)
        add("pyramid", builtin_pyramid)
        add("plane", builtin_plane)

        add("move", builtin_move)
        add("translate", builtin_move)
        add("rotate", builtin_rotate)
        add("scale", builtin_scale)
        add("name", builtin_name)
        add("color", builtin_color)
        add("material", builtin_material)
        add("merge", builtin_merge)
        add("group", builtin_group)
        add("export", builtin_export)
        add("load", builtin_load)
        add("info", builtin_info)
        add("template", builtin_template)
        add("pub", builtin_pub)
        add("import", builtin_import)
        add("clone", builtin_clone)
        add("count", builtin_count)
        add("area", builtin_area)

        add("round", builtin_round)
        add("pow", builtin_pow)
        add("min", builtin_min)
        add("max", builtin_max)

        add("print", builtin_print)
        add("println", builtin_print)
        add("str", builtin_str)
        add("int", builtin_int)
        add("float", builtin_float)
        add("len", builtin_len)
        add("push", builtin_push)
        add("range", builtin_range)

    def _safe_geom(self, span: Span | None, fn: Callable[..., Mesh], *args: Any) -> Mesh:
        try:
            return fn(*args)
        except ValueError as exc:
            raise self._err(str(exc), span) from exc

    # ------------------------------------------------------------------
    # Execution entry point
    # ------------------------------------------------------------------

    def execute(self, program: Program, *, source: str | None = None, filename: str = "<stdin>") -> Any:
        prev_source, prev_filename, prev_script_dir = self.source, self.filename, self.script_dir
        self.source = source
        self.filename = filename
        added_to_stack = False
        if filename not in ("<stdin>", "<repl>"):
            fpath = Path(filename)
            if fpath.is_file():
                resolved = fpath.resolve()
                self.script_dir = resolved.parent
                if resolved not in self._import_stack:
                    self._import_stack.add(resolved)
                    added_to_stack = True
        last: Any = None
        try:
            for stmt in program.statements:
                last = self._exec_stmt(stmt)
                if isinstance(last, Mesh):
                    self.last_mesh = last
        except ReturnSignal as sig:
            raise self._err("'return' outside of function", None) from sig
        finally:
            if added_to_stack:
                self._import_stack.discard(Path(filename).resolve())
            self.source = prev_source
            self.filename = prev_filename
            self.script_dir = prev_script_dir
        return last

    # ------------------------------------------------------------------
    # Statements
    # ------------------------------------------------------------------

    def _exec_block(self, block: BlockStmt, env: Environment) -> Any:
        prev = self.env
        self.env = env
        last: Any = None
        try:
            for stmt in block.statements:
                last = self._exec_stmt(stmt)
        finally:
            self.env = prev
        return last

    def _exec_stmt(self, stmt: Stmt) -> Any:
        if isinstance(stmt, LetStmt):
            val = self._eval_expr(stmt.value)
            self.env.define(stmt.name, val)
            return val

        if isinstance(stmt, AssignStmt):
            val = self._eval_expr(stmt.value)
            self.env.assign(stmt.name, val, stmt.span, self.source)
            return val

        if isinstance(stmt, FnStmt):
            fn = UserFunction(stmt=stmt, closure=self.env)
            self.env.define(stmt.name, fn)
            return fn

        if isinstance(stmt, ReturnStmt):
            val = self._eval_expr(stmt.value) if stmt.value is not None else None
            raise ReturnSignal(val)

        if isinstance(stmt, IfStmt):
            if _is_truthy(self._eval_expr(stmt.condition)):
                return self._exec_block(stmt.then_branch, Environment(self.env))
            if stmt.else_branch is not None:
                if isinstance(stmt.else_branch, IfStmt):
                    return self._exec_stmt(stmt.else_branch)
                return self._exec_block(stmt.else_branch, Environment(self.env))
            return None

        if isinstance(stmt, ForStmt):
            iterable = self._eval_expr(stmt.iterable)
            if not isinstance(iterable, list):
                raise self._err(
                    f"for-loop expects a list or range, got {type(iterable).__name__}",
                    stmt.iterable.span,
                )
            last: Any = None
            for item in iterable:
                loop_env = Environment(self.env)
                loop_env.define(stmt.var_name, item)
                last = self._exec_block(stmt.body, loop_env)
            return last

        if isinstance(stmt, BlockStmt):
            return self._exec_block(stmt, Environment(self.env))

        if isinstance(stmt, ExprStmt):
            return self._eval_expr(stmt.expr)

        raise self._err(f"Unknown statement type: {type(stmt).__name__}")

    # ------------------------------------------------------------------
    # Expressions
    # ------------------------------------------------------------------

    def _eval_expr(self, expr: Expr) -> Any:
        if isinstance(expr, LiteralExpr):
            return expr.value

        if isinstance(expr, IdentExpr):
            return self.env.get(expr.name, expr.span, self.source)

        if isinstance(expr, ListExpr):
            return [self._eval_expr(el) for el in expr.elements]

        if isinstance(expr, UnaryExpr):
            val = self._eval_expr(expr.operand)
            if expr.op == "-":
                if not _is_number(val):
                    raise self._err(f"Unary '-' expects a number, got {type(val).__name__}", expr.span)
                return -val
            if expr.op == "!":
                return not _is_truthy(val)
            raise self._err(f"Unknown unary operator '{expr.op}'", expr.span)

        if isinstance(expr, BinaryExpr):
            # Short-circuit logical operators
            if expr.op == "&&":
                left = self._eval_expr(expr.left)
                return _is_truthy(left) and _is_truthy(self._eval_expr(expr.right))
            if expr.op == "||":
                left = self._eval_expr(expr.left)
                return _is_truthy(left) or _is_truthy(self._eval_expr(expr.right))

            left = self._eval_expr(expr.left)
            right = self._eval_expr(expr.right)
            return self._eval_binary(expr.op, left, right, expr.span)

        if isinstance(expr, RangeExpr):
            start = self._require_int(self._eval_expr(expr.start), "range start", expr.start.span)
            end = self._require_int(self._eval_expr(expr.end), "range end", expr.end.span)
            stop = end + 1 if expr.inclusive else end
            return list(range(start, stop))

        if isinstance(expr, PipeExpr):
            lhs = self._eval_expr(expr.left)
            if isinstance(expr.right, CallExpr):
                callee = self._eval_expr(expr.right.callee)
                pos_args = [lhs]
                kw_args: dict[str, Any] = {}
                for arg in expr.right.args:
                    val = self._eval_expr(arg.value)
                    if arg.name is not None:
                        if arg.name in kw_args:
                            raise self._err(f"Duplicate named argument '{arg.name}'", arg.span)
                        kw_args[arg.name] = val
                    else:
                        pos_args.append(val)
                return self._call(callee, pos_args, kw_args, expr.right.span)
            if isinstance(expr.right, IdentExpr):
                callee = self._eval_expr(expr.right)
                return self._call(callee, [lhs], {}, expr.right.span)
            raise self._err("Right side of pipe ('->' or '|>') must be a function or call", expr.right.span)

        if isinstance(expr, CallExpr):
            callee = self._eval_expr(expr.callee)
            pos_args: list[Any] = []
            kw_args = {}
            for arg in expr.args:
                val = self._eval_expr(arg.value)
                if arg.name is not None:
                    if arg.name in kw_args:
                        raise self._err(f"Duplicate named argument '{arg.name}'", arg.span)
                    kw_args[arg.name] = val
                else:
                    pos_args.append(val)
            return self._call(callee, pos_args, kw_args, expr.span)

        if isinstance(expr, IndexExpr):
            target = self._eval_expr(expr.target)
            idx = self._eval_expr(expr.index)
            if not isinstance(target, (list, str)):
                raise self._err(f"Cannot index into {type(target).__name__}", expr.target.span)
            if not _is_int(idx):
                raise self._err(f"Index must be an integer, got {type(idx).__name__}", expr.index.span)
            if idx < -len(target) or idx >= len(target):
                raise self._err(f"Index {idx} out of range for length {len(target)}", expr.index.span)
            return target[idx]

        raise self._err(f"Unknown expression type: {type(expr).__name__}")

    def _eval_binary(self, op: str, left: Any, right: Any, span: Span) -> Any:
        if op == "+":
            if _is_number(left) and _is_number(right):
                return left + right
            if isinstance(left, str) and isinstance(right, str):
                return left + right
            if isinstance(left, Mesh) and isinstance(right, Mesh):
                return merge_meshes([left, right])
            if isinstance(left, list) and isinstance(right, list):
                return left + right
            raise self._err(
                f"Operator '+' not supported for {type(left).__name__} and {type(right).__name__}",
                span,
            )

        if op == "-":
            if _is_number(left) and _is_number(right):
                return left - right
            raise self._err(f"Operator '-' expects numbers, got {type(left).__name__} and {type(right).__name__}", span)

        if op == "*":
            if _is_number(left) and _is_number(right):
                return left * right
            raise self._err(f"Operator '*' expects numbers, got {type(left).__name__} and {type(right).__name__}", span)

        if op == "/":
            if _is_number(left) and _is_number(right):
                if right == 0:
                    raise self._err("Division by zero", span)
                return left / right
            raise self._err(f"Operator '/' expects numbers, got {type(left).__name__} and {type(right).__name__}", span)

        if op == "%":
            if _is_number(left) and _is_number(right):
                if right == 0:
                    raise self._err("Modulo by zero", span)
                return left % right
            raise self._err(f"Operator '%' expects numbers, got {type(left).__name__} and {type(right).__name__}", span)

        if op == "==":
            return left == right
        if op == "!=":
            return left != right

        if op in ("<", "<=", ">", ">="):
            if (_is_number(left) and _is_number(right)) or (isinstance(left, str) and isinstance(right, str)):
                if op == "<":
                    return left < right
                if op == "<=":
                    return left <= right
                if op == ">":
                    return left > right
                return left >= right
            raise self._err(
                f"Operator '{op}' expects two numbers or two strings",
                span,
            )

        raise self._err(f"Unknown binary operator '{op}'", span)

    def _call(self, callee: Any, pos_args: list[Any], kw_args: dict[str, Any], span: Span) -> Any:
        if isinstance(callee, BuiltinFunction):
            return callee.fn(pos_args, kw_args, span)

        if isinstance(callee, UserFunction):
            fn_stmt = callee.stmt
            call_env = Environment(callee.closure)
            params = fn_stmt.params
            param_names = [p.name for p in params]

            if len(pos_args) > len(params):
                raise self._err(
                    f"{fn_stmt.name}() expects at most {len(params)} argument(s), got {len(pos_args)}",
                    span,
                )

            bound: dict[str, Any] = {}
            for p, val in zip(params, pos_args):
                bound[p.name] = val

            for k, v in kw_args.items():
                if k not in param_names:
                    raise self._err(f"{fn_stmt.name}() got unexpected named argument '{k}'", span)
                if k in bound:
                    raise self._err(f"{fn_stmt.name}() received multiple values for argument '{k}'", span)
                bound[k] = v

            for p in params:
                if p.name in bound:
                    call_env.define(p.name, bound[p.name])
                elif p.default is not None:
                    # Evaluate default in closure scope
                    prev = self.env
                    self.env = callee.closure
                    try:
                        call_env.define(p.name, self._eval_expr(p.default))
                    finally:
                        self.env = prev
                else:
                    raise self._err(f"{fn_stmt.name}() missing required argument '{p.name}'", span)

            try:
                self._exec_block(fn_stmt.body, call_env)
            except ReturnSignal as sig:
                return sig.value
            return None

        raise self._err(f"Object {_format_value(callee)} is not callable", span)
