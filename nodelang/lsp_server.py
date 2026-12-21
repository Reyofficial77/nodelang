"""Pure-Python Language Server Protocol (LSP) server for NodeLang.

Runs over binary stdio (Content-Length JSON-RPC 2.0 framing) with zero external
dependencies. Used by the Zed extension and any LSP-compatible editor.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from typing import Any, BinaryIO

from . import __version__
from .errors import NodeLangError
from .exporters import EXPORT_FORMATS
from .lexer import tokenize
from .parser import parse

TOKEN_TYPES: tuple[str, ...] = (
    "keyword",
    "class",
    "function",
    "variable",
    "parameter",
    "number",
    "string",
    "comment",
    "operator",
)
TOKEN_MODIFIERS: tuple[str, ...] = ("declaration", "readonly", "defaultLibrary")

_TYPE_IDX = {name: i for i, name in enumerate(TOKEN_TYPES)}
_MOD_IDX = {name: 1 << i for i, name in enumerate(TOKEN_MODIFIERS)}

_KEYWORD_SET = frozenset({
    "create", "let", "fn", "return", "if", "else", "for", "in", "true", "false", "True", "False", "null",
})
_PRIMITIVE_SET = frozenset({"cube", "sphere", "cylinder", "cone", "pyramid", "plane"})
_CONSTANT_SET = frozenset({"PI", "pi", "TAU"})


@dataclass(frozen=True)
class BuiltinDoc:
    name: str
    category: str  # "primitive" | "transform" | "scene" | "math" | "util" | "constant"
    signature: str
    snippet: str
    description: str
    params: tuple[tuple[str, str | None, str], ...] = ()
    pipe_snippet: str | None = None
    pipeable: bool = False
    example: str = ""


_BUILTINS: tuple[BuiltinDoc, ...] = (
    # Constants
    BuiltinDoc("PI", "constant", "PI: float", "PI", "Mathematical constant pi (3.141592653589793)."),
    BuiltinDoc("pi", "constant", "pi: float", "pi", "Lowercase alias for PI."),
    BuiltinDoc("TAU", "constant", "TAU: float", "TAU", "Full circle constant 2 * PI."),

    # 3D Primitives
    BuiltinDoc(
        "cube", "primitive", "cube(size = 1.0) | cube(width, height, depth)", "cube(${1:2})",
        "Create a centered cube or rectangular box with outward CCW faces.",
        (("size", "1.0", "Uniform side length"), ("width", "1.0", "Size along X"), ("height", "1.0", "Size along Y"), ("depth", "1.0", "Size along Z")),
        example='cube(4):\n    move(0, 2, 0)\n    export("out/cube.glb")',
    ),
    BuiltinDoc(
        "sphere", "primitive", "sphere(radius = 1.0, segments = 16, rings = 12)",
        "sphere(radius: ${1:1.0}, segments: ${2:16}, rings: ${3:12})",
        "Create a UV sphere centered at the origin.",
        (("radius", "1.0", "Sphere radius (> 0)"), ("segments", "16", "Horizontal divisions (>= 3)"), ("rings", "12", "Vertical divisions (>= 2)")),
    ),
    BuiltinDoc(
        "cylinder", "primitive", "cylinder(radius = 1.0, height = 2.0, segments = 24, radius_top = null)",
        "cylinder(radius: ${1:1.0}, height: ${2:2.0}, segments: ${3:24})",
        "Create a cylinder, frustum, or cone centered at the origin.",
        (("radius", "1.0", "Bottom radius (>= 0)"), ("height", "2.0", "Height along Y (> 0)"), ("segments", "24", "Radial segments (>= 3)"), ("radius_top", "null", "Optional top radius")),
    ),
    BuiltinDoc(
        "cone", "primitive", "cone(radius = 1.0, height = 2.0, segments = 24)",
        "cone(radius: ${1:1.0}, height: ${2:2.0}, segments: ${3:24})",
        "Create an upward-pointing cone centered at the origin.",
        (("radius", "1.0", "Base radius (> 0)"), ("height", "2.0", "Cone height (> 0)"), ("segments", "24", "Radial segments (>= 3)")),
    ),
    BuiltinDoc(
        "pyramid", "primitive", "pyramid(base = 1.0, height = 1.0, sides = 4)",
        "pyramid(base: ${1:2.0}, height: ${2:2.0}, sides: ${3:4})",
        "Create an n-sided pyramid (sides = 4 gives an axis-aligned square base).",
        (("base", "1.0", "Base edge length (> 0)"), ("height", "1.0", "Height along Y (> 0)"), ("sides", "4", "Base sides (>= 3)")),
    ),
    BuiltinDoc(
        "plane", "primitive", "plane(width = 1.0, depth = 1.0, subdivisions = 1)",
        "plane(width: ${1:10.0}, depth: ${2:10.0}, subdivisions: ${3:4})",
        "Create a horizontal XZ plane at y = 0 facing +Y.",
        (("width", "1.0", "Size along X (> 0)"), ("depth", "1.0", "Size along Z (> 0)"), ("subdivisions", "1", "Grid divisions (>= 1)")),
    ),

    # Transforms & Scene
    BuiltinDoc(
        "move", "transform", "move(mesh, x = 0, y = 0, z = 0)", "move(${1:mesh}, ${2:0}, ${3:0}, ${4:0})",
        "Translate a Mesh without mutating the original.",
        (("mesh", None, "Target Mesh (auto-filled when piped)"), ("x", "0", "Offset X"), ("y", "0", "Offset Y"), ("z", "0", "Offset Z")),
        pipe_snippet="move(${1:0}, ${2:0}, ${3:0})", pipeable=True,
    ),
    BuiltinDoc(
        "translate", "transform", "translate(mesh, x = 0, y = 0, z = 0)", "translate(${1:mesh}, ${2:0}, ${3:0}, ${4:0})",
        "Alias for move().",
        (("mesh", None, "Target Mesh (auto-filled when piped)"), ("x", "0", "Offset X"), ("y", "0", "Offset Y"), ("z", "0", "Offset Z")),
        pipe_snippet="translate(${1:0}, ${2:0}, ${3:0})", pipeable=True,
    ),
    BuiltinDoc(
        "rotate", "transform", "rotate(mesh, x = 0, y = 0, z = 0)", "rotate(${1:mesh}, ${2:0}, ${3:0}, ${4:0})",
        "Rotate a Mesh around X, then Y, then Z axes (degrees).",
        (("mesh", None, "Target Mesh (auto-filled when piped)"), ("x", "0", "Angle X (deg)"), ("y", "0", "Angle Y (deg)"), ("z", "0", "Angle Z (deg)")),
        pipe_snippet="rotate(${1:0}, ${2:0}, ${3:0})", pipeable=True,
    ),
    BuiltinDoc(
        "scale", "transform", "scale(mesh, x = 1, y = null, z = null)", "scale(${1:mesh}, ${2:1}, ${3:1}, ${4:1})",
        "Scale a Mesh (single value = uniform; negative flips winding).",
        (("mesh", None, "Target Mesh (auto-filled when piped)"), ("x", "1", "Uniform or X scale"), ("y", "null", "Optional Y scale"), ("z", "null", "Optional Z scale")),
        pipe_snippet="scale(${1:1}, ${2:1}, ${3:1})", pipeable=True,
    ),
    BuiltinDoc(
        "name", "scene", "name(mesh, label)", 'name(${1:mesh}, "${2:object}")',
        "Assign an object name to a Mesh.",
        (("mesh", None, "Target Mesh (auto-filled when piped)"), ("label", '""', "Object name")),
        pipe_snippet='name("${1:object}")', pipeable=True,
    ),
    BuiltinDoc(
        "color", "scene", "color(mesh, value) | color(mesh, r, g, b)", 'color(${1:mesh}, "${2:#F5CD30}")',
        "Apply an sRGB color/material (hex, color name, or RGB 0..1 / 0..255).",
        (("mesh", None, "Target Mesh (auto-filled when piped)"), ("hex", '"#F5CD30"', "Hex '#RRGGBB' / '#RGB' or color name")),
        pipe_snippet='color("${1:#F5CD30}")', pipeable=True,
        example='cube(2):\n    color("#F5CD30")',
    ),
    BuiltinDoc(
        "material", "scene", "material(mesh, path, scale = 1.0, repeat_x = null, repeat_y = null)",
        'material(${1:mesh}, "${2:textures/stone.png}")',
        "Apply an image-based texture material (.png, .jpg, .webp, .bmp, .gif) with automatic box UV projection.",
        (
            ("mesh", None, "Target Mesh (auto-filled when piped)"),
            ("path", '"textures/stone.png"', "Image file path"),
            ("scale", "1.0", "Uniform UV tiling scale (> 0)"),
            ("repeat_x", "null", "Optional horizontal UV repeat"),
            ("repeat_y", "null", "Optional vertical UV repeat"),
        ),
        pipe_snippet='material("${1:textures/stone.png}")', pipeable=True,
        example='cube(2):\n    material("textures/stone.png", scale: 2.0)\n    export("out/stone.glb")',
    ),
    BuiltinDoc(
        "merge", "scene", "merge(...items)", "merge(${1:a}, ${2:b})",
        "Combine multiple Meshes (or lists of Meshes) into one scene Mesh.",
        (("items", None, "Meshes or nested lists"),),
        pipe_snippet="merge(${1:other})", pipeable=True,
    ),
    BuiltinDoc(
        "group", "scene", "group(label, ...items)", 'group("${1:group_name}", ${2:a}, ${3:b})',
        "Merge multiple Meshes and rename them under a shared label.",
        (("label", None, "Group prefix"), ("items", None, "Meshes or lists")),
    ),
    BuiltinDoc(
        "export", "scene", 'export(target, filename = "output.obj", format = null)',
        'export(${1:mesh}, "out/${2:model}.${3|obj,glb,gltf,stl,ply,3mf,dae,usda,off,x3d,dxf,scad,xyz|}")',
        "Export a Mesh to 13 native 3D formats (auto-detected by extension).",
        (("target", None, "Mesh or list of Meshes (auto-filled when piped)"), ("filename", '"output.obj"', "Output file path"), ("format", "null", 'Optional format override (e.g. "stl_ascii")')),
        pipe_snippet='export("out/${1:model}.${2|obj,glb,gltf,stl,ply,3mf,dae,usda,off,x3d,dxf,scad,xyz|}")', pipeable=True,
    ),
    BuiltinDoc(
        "load", "scene", "load(filename)", 'load("${1:model.obj}")',
        "Load an existing 3D mesh from disk (.obj, .stl binary/ASCII, .off, .ply).",
        (("filename", None, "Input mesh file path"),),
    ),
    BuiltinDoc(
        "info", "scene", "info(mesh)", "info(${1:mesh})",
        "Print object/vertex/face counts and bounds, then return the Mesh.",
        (("mesh", None, "Target Mesh (auto-filled when piped)"),),
        pipe_snippet="info()", pipeable=True,
    ),

    # Templates & Cloning
    BuiltinDoc(
        "template", "scene", 'template(...items) | template("name", ...items)', "template(${1:mesh})",
        "Register a reusable 3D template exportable with pub(True) and import().",
        (("items", None, "Meshes or lists of Meshes"),),
        pipe_snippet="template()", pipeable=True,
        example="pub(True)\ntemplate(dirt, grass)",
    ),
    BuiltinDoc(
        "pub", "scene", "pub(True | False)", "pub(${1|True,False|})",
        "Publish or hide the current file's template(s) for import() in other files.",
        (("flag", "True", "True to publish, False to keep private"),),
        pipe_snippet="pub(${1|True,False|})", pipeable=True,
    ),
    BuiltinDoc(
        "import", "scene", 'import(name, template_name = null)', 'import("${1:dirt_block}")',
        "Import a published template (pub(True)) from another .node file.",
        (("name", None, "Template name or relative path"), ("template_name", "null", "Optional named template inside file")),
        example='create blok = import("dirt_block")',
    ),
    BuiltinDoc(
        "clone", "scene", "clone(target, count = 1, area = expand, ...)", "clone(${1:obj})",
        "Clone a Mesh/template without bounding-box overlap. Chain with count(n) and area(type).",
        (("target", None, "Mesh or list of Meshes"), ("count", "1", "Number of instances"), ("area", '"expand"', "Area layout type")),
        pipe_snippet="clone(${1:9})", pipeable=True,
        example="clone(blok):\n    count(25)\n    area(expand)",
    ),
    BuiltinDoc(
        "count", "scene", "count(mesh, n)", "count(${1:mesh}, ${2:9})",
        "Set the number of non-overlapping clones for a clone() pipeline.",
        (("mesh", None, "Target Mesh (auto-filled when piped)"), ("n", "1", "Clone count (>= 1)")),
        pipe_snippet="count(${1:9})", pipeable=True,
    ),
    BuiltinDoc(
        "area", "scene", "area(mesh, type = expand, ...opts)", "area(${1:mesh}, ${2|expand,grid,line,stack,wall,circle,spiral,hex,scatter,terrain,cube_grid|})",
        "Choose a non-overlapping layout area for cloned objects.",
        (("mesh", None, "Target Mesh (auto-filled when piped)"), ("type", '"expand"', "expand, grid, line, stack, wall, circle, spiral, hex, scatter, terrain, cube_grid")),
        pipe_snippet="area(${1|expand,grid,line,stack,wall,circle,spiral,hex,scatter,terrain,cube_grid|})", pipeable=True,
    ),

    # Area layout constants
    BuiltinDoc("expand", "constant", "expand: string", "expand", "Outward square-spiral flood fill on XZ (flush like spreading dirt blocks)."),
    BuiltinDoc("grid", "constant", "grid: string", "grid", "Centered rectangular XZ grid (supports cols:, gap:)."),
    BuiltinDoc("line", "constant", "line: string", "line", "Centered line along axis: 'x', 'y', or 'z'."),
    BuiltinDoc("stack", "constant", "stack: string", "stack", "Vertical tower stacked along +Y."),
    BuiltinDoc("wall", "constant", "wall: string", "wall", "Vertical XY wall (supports cols:, stagger:, gap:)."),
    BuiltinDoc("circle", "constant", "circle: string", "circle", "Non-overlapping XZ circle (supports radius:, face_center:, gap:)."),
    BuiltinDoc("spiral", "constant", "spiral: string", "spiral", "Outward non-overlapping XZ spiral."),
    BuiltinDoc("hex", "constant", "hex: string", "hex", "Hexagonal close-packed axial rings on XZ."),
    BuiltinDoc("scatter", "constant", "scatter: string", "scatter", "Deterministic non-overlapping XZ scatter (supports seed:, radius:, gap:)."),
    BuiltinDoc("terrain", "constant", "terrain: string", "terrain", "Spreading XZ blocks with organic height layers (supports seed:, layers:, gap:)."),
    BuiltinDoc("cube_grid", "constant", "cube_grid: string", "cube_grid", "3D cubic lattice (supports cols:, layers:, gap:)."),

    # Math
    BuiltinDoc("sin", "math", "sin(x)", "sin(${1:x})", "Sine of x (radians).", (("x", None, "Angle in radians"),)),
    BuiltinDoc("cos", "math", "cos(x)", "cos(${1:x})", "Cosine of x (radians).", (("x", None, "Angle in radians"),)),
    BuiltinDoc("tan", "math", "tan(x)", "tan(${1:x})", "Tangent of x (radians).", (("x", None, "Angle in radians"),)),
    BuiltinDoc("sqrt", "math", "sqrt(x)", "sqrt(${1:x})", "Square root of x.", (("x", None, "Non-negative number"),)),
    BuiltinDoc("abs", "math", "abs(x)", "abs(${1:x})", "Absolute value of x.", (("x", None, "Numeric value"),)),
    BuiltinDoc("min", "math", "min(...values)", "min(${1:a}, ${2:b})", "Smallest value.", (("values", None, "Comparable values"),)),
    BuiltinDoc("max", "math", "max(...values)", "max(${1:a}, ${2:b})", "Largest value.", (("values", None, "Comparable values"),)),
    BuiltinDoc("floor", "math", "floor(x)", "floor(${1:x})", "Round down to integer.", (("x", None, "Numeric value"),)),
    BuiltinDoc("ceil", "math", "ceil(x)", "ceil(${1:x})", "Round up to integer.", (("x", None, "Numeric value"),)),
    BuiltinDoc("round", "math", "round(x, digits = 0)", "round(${1:x})", "Round number.", (("x", None, "Numeric value"), ("digits", "0", "Decimal digits"))),
    BuiltinDoc("pow", "math", "pow(base, exponent)", "pow(${1:base}, ${2:exp})", "Raise base to exponent.", (("base", None, "Base"), ("exponent", None, "Exponent"))),
    BuiltinDoc("rad", "math", "rad(degrees)", "rad(${1:degrees})", "Convert degrees to radians.", (("degrees", None, "Degrees"),)),
    BuiltinDoc("deg", "math", "deg(radians)", "deg(${1:radians})", "Convert radians to degrees.", (("radians", None, "Radians"),)),

    # Utilities
    BuiltinDoc("print", "util", "print(...args)", "print(${1:value})", "Print values separated by spaces.", (("args", None, "Values"),)),
    BuiltinDoc("println", "util", "println(...values)", 'println("${1:Hello world}")', "Print values to console followed by a newline.", (("values", None, "Values to print"),)),
    BuiltinDoc("str", "util", "str(value)", "str(${1:value})", "Convert value to string.", (("value", None, "Value"),)),
    BuiltinDoc("int", "util", "int(value)", "int(${1:value})", "Convert value to integer.", (("value", None, "Value"),)),
    BuiltinDoc("float", "util", "float(value)", "float(${1:value})", "Convert value to float.", (("value", None, "Value"),)),
    BuiltinDoc("len", "util", "len(target)", "len(${1:items})", "Length of list/string or Mesh part count.", (("target", None, "List, string, or Mesh"),)),
    BuiltinDoc("push", "util", "push(list, item)", "push(${1:list}, ${2:item})", "Append item to list and return list.", (("list", None, "Target list"), ("item", None, "Item"))),
    BuiltinDoc("range", "util", "range(start, end, step = 1)", "range(${1:0}, ${2:6})", "Generate list of integers.", (("start", None, "Start"), ("end", None, "Exclusive end"), ("step", "1", "Step"))),
)

_BUILTIN_MAP: dict[str, BuiltinDoc] = {b.name: b for b in _BUILTINS}

_KEYWORDS: tuple[tuple[str, str, str], ...] = (
    ("create", "create ${1:name} = ${2:cube(2)}:\n    $0", "Create variable or 3D pipeline"),
    ("let", "let ${1:name} = ${2:value}", "Declare variable"),
    ("fn", "fn ${1:name}(${2:}) {\n    $0\n}", "Declare function"),
    ("return", "return ${1:value}", "Return from function"),
    ("if", "if ${1:condition} {\n    $0\n}", "Conditional branch"),
    ("else", "else {\n    $0\n}", "Alternative branch"),
    ("for", "for ${1:i} in ${2:0}..${3:6} {\n    $0\n}", "For loop"),
    ("in", "in", "Iterable keyword"),
    ("true", "true", "Boolean true"),
    ("false", "false", "Boolean false"),
    ("null", "null", "Null value"),
)

_EXPORT_EXTENSIONS: tuple[tuple[str, str], ...] = tuple(
    (ext.lstrip("."), fmt.description)
    for fmt in EXPORT_FORMATS
    for ext in fmt.extensions[:1]
)


# ---------------------------------------------------------------------------
# Context analysis helpers
# ---------------------------------------------------------------------------

def _visual_indent(line: str) -> int:
    col = 0
    for ch in line:
        if ch == " ":
            col += 1
        elif ch == "\t":
            col += 4 - (col % 4)
        else:
            break
    return col


def _strip_comments_and_strings(text: str) -> str:
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == '"':
            out.append(" ")
            i += 1
            while i < n:
                if text[i] == "\\" and i + 1 < n:
                    out.append("  ")
                    i += 2
                    continue
                c = text[i]
                out.append("\n" if c == "\n" else " ")
                i += 1
                if c == '"':
                    break
            continue
        if ch == "#" or (ch == "/" and nxt == "/"):
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
            continue
        if ch == "/" and nxt == "*":
            out.append("  ")
            i += 2
            while i < n:
                if text[i] == "*" and i + 1 < n and text[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _line_ends_with_colon(raw_line: str) -> bool:
    in_string = False
    cleaned: list[str] = []
    i = 0
    n = len(raw_line)
    while i < n:
        ch = raw_line[i]
        nxt = raw_line[i + 1] if i + 1 < n else ""
        if in_string:
            cleaned.append(ch)
            if ch == "\\" and i + 1 < n:
                cleaned.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
            continue
        if ch == '"':
            in_string = True
            cleaned.append(ch)
        elif ch == "#" or (ch == "/" and nxt == "/"):
            break
        else:
            cleaned.append(ch)
        i += 1
    return "".join(cleaned).rstrip().endswith(":")


def _is_pipe_context(line_prefix: str) -> bool:
    return bool(re.search(r"(?:->|\|>)\s*[A-Za-z_]*$", line_prefix))


def _is_indented_pipe_context(text_before: str) -> bool:
    lines = text_before.splitlines()
    if text_before.endswith("\n"):
        lines.append("")
    if len(lines) < 2:
        return False
    current_line = lines[-1]
    if not re.match(r"^\s*[A-Za-z_]*$", current_line):
        return False
    cur_indent = _visual_indent(current_line)
    if cur_indent == 0:
        return False
    for line in reversed(lines[:-1]):
        trimmed = line.strip()
        if not trimmed or trimmed.startswith("//") or trimmed.startswith("#"):
            continue
        if _visual_indent(line) >= cur_indent:
            continue
        return _line_ends_with_colon(line)
    return False


def _is_export_string_context(line_prefix: str) -> bool:
    return bool(re.search(r'\bexport\s*\(\s*(?:[^,"\']*,\s*)?"[^"]*\.([A-Za-z0-9]*)$', line_prefix))


def _find_enclosing_call(text_before: str) -> tuple[str, int, bool] | None:
    # Ensure cursor is not inside an unclosed string literal
    in_string = False
    i = 0
    while i < len(text_before):
        ch = text_before[i]
        if in_string:
            if ch == "\\" and i + 1 < len(text_before):
                i += 2
                continue
            if ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        i += 1
    if in_string:
        return None

    masked = _strip_comments_and_strings(text_before)
    paren_depth = 0
    bracket_depth = 0
    commas = 0
    for idx in range(len(masked) - 1, -1, -1):
        ch = masked[idx]
        if ch == ")":
            paren_depth += 1
        elif ch == "(":
            if paren_depth == 0 and bracket_depth == 0:
                before_paren = masked[:idx]
                m = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*$", before_paren)
                if not m:
                    return None
                name = m.group(1)
                before_ident = before_paren[: m.start()]
                is_piped = bool(re.search(r"(?:->|\|>)\s*$", before_ident))
                if not is_piped:
                    last_nl = before_ident.rfind("\n")
                    line_before_call = before_ident[last_nl + 1 :]
                    if re.match(r"^\s+$", line_before_call):
                        is_piped = _is_indented_pipe_context(before_paren)
                return (name, commas, is_piped)
            if paren_depth > 0:
                paren_depth -= 1
        elif ch == "]":
            bracket_depth += 1
        elif ch == "[":
            if bracket_depth > 0:
                bracket_depth -= 1
        elif ch == "," and paren_depth == 0 and bracket_depth == 0:
            commas += 1
    return None


def _extract_symbols(text: str) -> tuple[list[str], dict[str, BuiltinDoc]]:
    cleaned = _strip_comments_and_strings(text)
    vars_set: set[str] = set()
    funcs: dict[str, BuiltinDoc] = {}

    for m in re.finditer(r"\b(?:create|let)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=", cleaned):
        vars_set.add(m.group(1))
    for m in re.finditer(r"\bfor\s+([A-Za-z_][A-Za-z0-9_]*)\s+in\b", cleaned):
        vars_set.add(m.group(1))

    for m in re.finditer(r"\bfn\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)", text):
        if cleaned[m.start() : m.start() + 2] != "fn":
            continue
        name = m.group(1)
        raw_params = m.group(2).strip()
        params: list[tuple[str, str | None, str]] = []
        if raw_params:
            for raw_p in raw_params.split(","):
                if "=" in raw_p:
                    pname, default = raw_p.split("=", 1)
                    params.append((pname.strip(), default.strip(), "Parameter"))
                else:
                    pname = raw_p.strip()
                    if pname:
                        params.append((pname, None, "Parameter"))
        funcs[name] = BuiltinDoc(
            name=name,
            category="user",
            signature=f"{name}({raw_params})",
            snippet=f"{name}(" + ", ".join(f"${{{i + 1}:{p[0]}}}" for i, p in enumerate(params)) + ")",
            description="User-defined NodeLang function in this file.",
            params=tuple(params),
            pipe_snippet=f"{name}(" + ", ".join(f"${{{i + 1}:{p[0]}}}" for i, p in enumerate(params[1:])) + ")",
            pipeable=len(params) > 0,
        )

    return sorted(vars_set), funcs


def _position_to_offset(text: str, line: int, character: int) -> int:
    lines = text.splitlines(keepends=True)
    if line < 0:
        return 0
    if line >= len(lines):
        return len(text)
    return sum(len(l) for l in lines[:line]) + min(max(0, character), len(lines[line]))


def _word_at_position(text: str, line: int, character: int) -> str | None:
    lines = text.splitlines()
    if line < 0 or line >= len(lines):
        return None
    row = lines[line]
    if not row:
        return None
    idx = min(max(0, character), len(row))
    start = idx
    while start > 0 and re.match(r"[A-Za-z0-9_]", row[start - 1]):
        start -= 1
    end = idx
    while end < len(row) and re.match(r"[A-Za-z0-9_]", row[end]):
        end += 1
    return row[start:end] if end > start else None


def _format_markdown(doc: BuiltinDoc) -> str:
    parts = [f"```nodelang\n{doc.signature}\n```", doc.description]
    if doc.params:
        lines = ["**Parameters:**"]
        for pname, default, pdoc in doc.params:
            suffix = f" = `{default}`" if default is not None else ""
            lines.append(f"- `{pname}`{suffix} — {pdoc}")
        parts.append("\n".join(lines))
    if doc.example:
        parts.append(f"**Example:**\n```nodelang\n{doc.example}\n```")
    return "\n\n".join(parts)


def _encode_semantic_tokens(text: str) -> list[int]:
    raw_tokens: list[tuple[int, int, int, int, int]] = []
    in_block = False

    for line_num, row in enumerate(text.splitlines()):
        n = len(row)
        i = 0
        prev_word = ""
        while i < n:
            if in_block:
                close_idx = row.find("*/", i)
                if close_idx == -1:
                    raw_tokens.append((line_num, i, n - i, _TYPE_IDX["comment"], 0))
                    i = n
                else:
                    raw_tokens.append((line_num, i, close_idx + 2 - i, _TYPE_IDX["comment"], 0))
                    i = close_idx + 2
                    in_block = False
                continue

            ch = row[i]
            nxt = row[i + 1] if i + 1 < n else ""

            if ch in (" ", "\t"):
                i += 1
                continue
            if ch == "#" or (ch == "/" and nxt == "/"):
                raw_tokens.append((line_num, i, n - i, _TYPE_IDX["comment"], 0))
                break
            if ch == "/" and nxt == "*":
                close_idx = row.find("*/", i + 2)
                if close_idx == -1:
                    raw_tokens.append((line_num, i, n - i, _TYPE_IDX["comment"], 0))
                    in_block = True
                    break
                raw_tokens.append((line_num, i, close_idx + 2 - i, _TYPE_IDX["comment"], 0))
                i = close_idx + 2
                continue
            if ch == '"':
                j = i + 1
                while j < n:
                    if row[j] == "\\" and j + 1 < n:
                        j += 2
                        continue
                    if row[j] == '"':
                        j += 1
                        break
                    j += 1
                raw_tokens.append((line_num, i, j - i, _TYPE_IDX["string"], 0))
                i = j
                prev_word = ""
                continue
            if ch.isdigit():
                j = i + 1
                while j < n and (row[j].isdigit() or row[j] == "_"):
                    j += 1
                if j + 1 < n and row[j] == "." and row[j + 1].isdigit():
                    j += 1
                    while j < n and (row[j].isdigit() or row[j] == "_"):
                        j += 1
                raw_tokens.append((line_num, i, j - i, _TYPE_IDX["number"], 0))
                i = j
                prev_word = ""
                continue
            if ch.isalpha() or ch == "_":
                j = i + 1
                while j < n and (row[j].isalnum() or row[j] == "_"):
                    j += 1
                word = row[i:j]
                rest = row[j:]
                length = j - i
                if word in _KEYWORD_SET:
                    raw_tokens.append((line_num, i, length, _TYPE_IDX["keyword"], 0))
                elif word in _CONSTANT_SET:
                    raw_tokens.append((line_num, i, length, _TYPE_IDX["variable"], _MOD_IDX["readonly"]))
                elif word in _PRIMITIVE_SET:
                    raw_tokens.append((line_num, i, length, _TYPE_IDX["class"], _MOD_IDX["defaultLibrary"]))
                elif prev_word == "fn":
                    raw_tokens.append((line_num, i, length, _TYPE_IDX["function"], _MOD_IDX["declaration"]))
                elif prev_word in ("create", "let", "for"):
                    raw_tokens.append((line_num, i, length, _TYPE_IDX["variable"], _MOD_IDX["declaration"]))
                elif re.match(r"^\s*:(?!\s*(?://.*|#.*)?$)", rest):
                    raw_tokens.append((line_num, i, length, _TYPE_IDX["parameter"], 0))
                elif word in _BUILTIN_MAP:
                    raw_tokens.append((line_num, i, length, _TYPE_IDX["function"], _MOD_IDX["defaultLibrary"]))
                elif re.match(r"^\s*\(", rest):
                    raw_tokens.append((line_num, i, length, _TYPE_IDX["function"], 0))
                else:
                    raw_tokens.append((line_num, i, length, _TYPE_IDX["variable"], 0))
                prev_word = word
                i = j
                continue

            three = row[i : i + 3]
            two = row[i : i + 2]
            if three == "..=":
                raw_tokens.append((line_num, i, 3, _TYPE_IDX["operator"], 0))
                i += 3
            elif two in ("->", "|>", "..", "==", "!=", "<=", ">=", "&&", "||"):
                raw_tokens.append((line_num, i, 2, _TYPE_IDX["operator"], 0))
                i += 2
            elif ch in "+-*/%=<>!":
                raw_tokens.append((line_num, i, 1, _TYPE_IDX["operator"], 0))
                i += 1
            else:
                i += 1
            prev_word = ""

    data: list[int] = []
    prev_line = 0
    prev_col = 0
    for line_num, col, length, ttype, tmod in raw_tokens:
        dline = line_num - prev_line
        dcol = col - prev_col if dline == 0 else col
        data.extend((dline, dcol, length, ttype, tmod))
        prev_line = line_num
        prev_col = col
    return data


# ---------------------------------------------------------------------------
# LSP Server core
# ---------------------------------------------------------------------------

def _completion_kind(category: str) -> int:
    # LSP CompletionItemKind: Class=7, Function=3, Constant=21, Variable=6, Keyword=14, Property=10, File=17
    if category == "primitive":
        return 7
    if category == "constant":
        return 21
    return 3


class LanguageServer:
    """Testable in-memory LSP message dispatcher for NodeLang."""

    def __init__(self) -> None:
        self.documents: dict[str, str] = {}
        self.shutdown_requested = False

    def _response(self, msg_id: Any, result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def _notification(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "method": method, "params": params}

    def _diagnostics_for(self, uri: str, text: str) -> dict[str, Any]:
        diagnostics: list[dict[str, Any]] = []
        try:
            tokens = tokenize(text, filename=uri)
            parse(tokens, source=text)
        except NodeLangError as err:
            line = max(0, (err.span.line - 1) if err.span else 0)
            col = max(0, (err.span.col - 1) if err.span else 0)
            length = max(1, err.span.length if err.span else 1)
            diagnostics.append({
                "range": {
                    "start": {"line": line, "character": col},
                    "end": {"line": line, "character": col + length},
                },
                "severity": 1,  # Error
                "source": "nodelang",
                "message": err.message,
            })
        return self._notification("textDocument/publishDiagnostics", {"uri": uri, "diagnostics": diagnostics})

    def _completions(self, uri: str, line: int, character: int) -> dict[str, Any]:
        text = self.documents.get(uri, "")
        offset = _position_to_offset(text, line, character)
        text_before = text[:offset]
        lines = text.splitlines()
        line_prefix = lines[line][:character] if 0 <= line < len(lines) else ""
        vars_list, user_funcs = _extract_symbols(text)
        items: list[dict[str, Any]] = []

        # 0. Export filename extension completions
        if _is_export_string_context(line_prefix):
            for ext, desc in _EXPORT_EXTENSIONS:
                items.append({
                    "label": ext,
                    "kind": 17,  # File
                    "detail": f".{ext} - {desc}",
                    "insertText": ext,
                    "sortText": f"0_{ext}",
                })
            return {"isIncomplete": False, "items": items}

        # 1. Pipe context ('->', '|>', or indented line under '...:')
        if _is_pipe_context(line_prefix) or _is_indented_pipe_context(text_before):
            for doc in _BUILTINS:
                if not doc.pipeable:
                    continue
                items.append({
                    "label": doc.name,
                    "kind": _completion_kind(doc.category),
                    "detail": doc.signature,
                    "documentation": {"kind": "markdown", "value": _format_markdown(doc)},
                    "insertText": doc.pipe_snippet or doc.snippet,
                    "insertTextFormat": 2,  # Snippet
                    "sortText": f"0_{doc.name}",
                })
            for fn in user_funcs.values():
                items.append({
                    "label": fn.name,
                    "kind": 3,
                    "detail": fn.signature,
                    "documentation": {"kind": "markdown", "value": _format_markdown(fn)},
                    "insertText": fn.pipe_snippet or fn.snippet,
                    "insertTextFormat": 2,
                    "sortText": f"1_{fn.name}",
                })
            return {"isIncomplete": False, "items": items}

        # 2. Named parameter suggestions inside a known call
        call = _find_enclosing_call(text_before)
        if call is not None:
            call_name, _, is_piped = call
            doc = _BUILTIN_MAP.get(call_name) or user_funcs.get(call_name)
            if doc and doc.params:
                start_idx = 1 if is_piped else 0
                for idx, (pname, default, pdoc) in enumerate(doc.params[start_idx:], start=start_idx):
                    if pname in ("items", "args", "values"):
                        continue
                    def_val = default if default is not None else ""
                    items.append({
                        "label": f"{pname}:",
                        "kind": 10,  # Property
                        "detail": f"named arg (default: {def_val})" if def_val else "named arg",
                        "documentation": {"kind": "markdown", "value": pdoc},
                        "insertText": f"{pname}: ${{1:{def_val}}}",
                        "insertTextFormat": 2,
                        "sortText": f"0_{idx:02d}_{pname}",
                    })

        # 3. General builtins
        for doc in _BUILTINS:
            rank = "1" if doc.category == "primitive" else ("2" if doc.category in ("transform", "scene") else "3")
            items.append({
                "label": doc.name,
                "kind": _completion_kind(doc.category),
                "detail": doc.signature,
                "documentation": {"kind": "markdown", "value": _format_markdown(doc)},
                "insertText": doc.snippet,
                "insertTextFormat": 2,
                "sortText": f"{rank}_{doc.name}",
            })

        # 4. User symbols
        for fn in user_funcs.values():
            items.append({
                "label": fn.name,
                "kind": 3,
                "detail": fn.signature,
                "documentation": {"kind": "markdown", "value": _format_markdown(fn)},
                "insertText": fn.snippet,
                "insertTextFormat": 2,
                "sortText": f"1_user_{fn.name}",
            })
        for v in vars_list:
            items.append({
                "label": v,
                "kind": 6,  # Variable
                "detail": "variable",
                "sortText": f"1_var_{v}",
            })

        # 5. Keywords
        for kw, snippet, detail in _KEYWORDS:
            items.append({
                "label": kw,
                "kind": 14,  # Keyword
                "detail": detail,
                "insertText": snippet,
                "insertTextFormat": 2,
                "sortText": f"4_{kw}",
            })

        return {"isIncomplete": False, "items": items}

    def handle_message(self, msg: dict[str, Any]) -> list[dict[str, Any]]:
        method = msg.get("method")
        msg_id = msg.get("id")
        params = msg.get("params") or {}

        if method == "initialize":
            return [self._response(msg_id, {
                "capabilities": {
                    "textDocumentSync": 1,  # Full sync
                    "completionProvider": {
                        "triggerCharacters": [">", ":", "(", ",", " ", "\t", "."],
                        "resolveProvider": False,
                    },
                    "hoverProvider": True,
                    "signatureHelpProvider": {
                        "triggerCharacters": ["(", ","],
                    },
                    "semanticTokensProvider": {
                        "legend": {
                            "tokenTypes": list(TOKEN_TYPES),
                            "tokenModifiers": list(TOKEN_MODIFIERS),
                        },
                        "full": True,
                    },
                },
                "serverInfo": {
                    "name": "nodelang-lsp",
                    "version": __version__,
                },
            })]

        if method == "initialized":
            return []

        if method == "shutdown":
            self.shutdown_requested = True
            return [self._response(msg_id, None)]

        if method == "exit":
            return []

        if method == "textDocument/didOpen":
            td = params.get("textDocument") or {}
            uri = td.get("uri", "")
            text = td.get("text", "")
            self.documents[uri] = text
            return [self._diagnostics_for(uri, text)]

        if method == "textDocument/didChange":
            td = params.get("textDocument") or {}
            uri = td.get("uri", "")
            changes = params.get("contentChanges") or []
            if changes:
                text = changes[-1].get("text", "")
                self.documents[uri] = text
                return [self._diagnostics_for(uri, text)]
            return []

        if method == "textDocument/didSave":
            td = params.get("textDocument") or {}
            uri = td.get("uri", "")
            text = params.get("text", self.documents.get(uri, ""))
            self.documents[uri] = text
            return [self._diagnostics_for(uri, text)]

        if method == "textDocument/didClose":
            td = params.get("textDocument") or {}
            uri = td.get("uri", "")
            self.documents.pop(uri, None)
            return [self._notification("textDocument/publishDiagnostics", {"uri": uri, "diagnostics": []})]

        if method == "textDocument/completion":
            td = params.get("textDocument") or {}
            pos = params.get("position") or {}
            return [self._response(msg_id, self._completions(td.get("uri", ""), int(pos.get("line", 0)), int(pos.get("character", 0))))]

        if method == "textDocument/hover":
            td = params.get("textDocument") or {}
            pos = params.get("position") or {}
            text = self.documents.get(td.get("uri", ""), "")
            word = _word_at_position(text, int(pos.get("line", 0)), int(pos.get("character", 0)))
            if not word:
                return [self._response(msg_id, None)]
            _, user_funcs = _extract_symbols(text)
            doc = _BUILTIN_MAP.get(word) or user_funcs.get(word)
            if not doc:
                return [self._response(msg_id, None)]
            return [self._response(msg_id, {
                "contents": {"kind": "markdown", "value": _format_markdown(doc)},
            })]

        if method == "textDocument/signatureHelp":
            td = params.get("textDocument") or {}
            pos = params.get("position") or {}
            text = self.documents.get(td.get("uri", ""), "")
            offset = _position_to_offset(text, int(pos.get("line", 0)), int(pos.get("character", 0)))
            call = _find_enclosing_call(text[:offset])
            if not call:
                return [self._response(msg_id, None)]
            call_name, arg_idx, is_piped = call
            _, user_funcs = _extract_symbols(text)
            doc = _BUILTIN_MAP.get(call_name) or user_funcs.get(call_name)
            if not doc or not doc.params:
                return [self._response(msg_id, None)]
            params_info = [
                {
                    "label": f"{pname} = {default}" if default is not None else pname,
                    "documentation": {"kind": "markdown", "value": pdoc},
                }
                for pname, default, pdoc in doc.params
            ]
            active_param = min(max(arg_idx + (1 if is_piped else 0), 0), len(params_info) - 1)
            return [self._response(msg_id, {
                "signatures": [{
                    "label": doc.signature,
                    "documentation": {"kind": "markdown", "value": doc.description},
                    "parameters": params_info,
                }],
                "activeSignature": 0,
                "activeParameter": active_param,
            })]

        if method == "textDocument/semanticTokens/full":
            td = params.get("textDocument") or {}
            text = self.documents.get(td.get("uri", ""), "")
            return [self._response(msg_id, {"data": _encode_semantic_tokens(text)})]

        # Unknown request with id -> return MethodNotFound
        if msg_id is not None:
            return [{
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }]
        return []


# ---------------------------------------------------------------------------
# Binary JSON-RPC 2.0 stdio transport
# ---------------------------------------------------------------------------

def _read_message(stream: BinaryIO) -> dict[str, Any] | None:
    headers: dict[str, str] = {}
    while True:
        raw = stream.readline()
        if not raw:
            return None
        line = raw.decode("ascii", errors="replace").strip()
        if not line:
            break
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()

    length_str = headers.get("content-length")
    if not length_str:
        return None
    length = int(length_str)
    body = stream.read(length)
    if len(body) < length:
        return None
    return json.loads(body.decode("utf-8"))


def _write_message(stream: BinaryIO, payload: dict[str, Any]) -> None:
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
    stream.write(header + body)
    stream.flush()


def run_lsp_stdio() -> int:
    """Run the NodeLang LSP server over stdin/stdout binary streams."""
    server = LanguageServer()
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer

    while True:
        msg = _read_message(stdin)
        if msg is None:
            break
        responses = server.handle_message(msg)
        for resp in responses:
            _write_message(stdout, resp)
        if msg.get("method") == "exit":
            break

    return 0 if server.shutdown_requested else 0
