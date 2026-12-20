"use strict";

/**
 * Pure NodeLang language metadata and context analyzers (no `vscode` dependency
 * so this module can be unit-tested directly with Node.js).
 */

const BUILTINS = [
  // ---- Constants ----
  {
    name: "PI",
    category: "constant",
    signature: "PI: float",
    snippet: "PI",
    pipeable: false,
    params: [],
    description: "Mathematical constant pi (3.141592653589793).",
    example: "let half_turn = PI",
  },
  {
    name: "pi",
    category: "constant",
    signature: "pi: float",
    snippet: "pi",
    pipeable: false,
    params: [],
    description: "Lowercase alias for PI (3.141592653589793).",
    example: "let half_turn = pi",
  },
  {
    name: "TAU",
    category: "constant",
    signature: "TAU: float",
    snippet: "TAU",
    pipeable: false,
    params: [],
    description: "Full circle constant 2 * PI (6.283185307179586).",
    example: "let angle = TAU / 6",
  },

  // ---- 3D Primitives ----
  {
    name: "cube",
    category: "primitive",
    signature: "cube(size = 1.0) | cube(width, height, depth)",
    snippet: "cube(${1:2})",
    pipeable: false,
    params: [
      { name: "size", default: "1.0", doc: "Uniform side length" },
      { name: "width", default: "1.0", doc: "Size along X axis" },
      { name: "height", default: "1.0", doc: "Size along Y axis" },
      { name: "depth", default: "1.0", doc: "Size along Z axis" },
    ],
    description: "Create a centered cube or rectangular box with outward CCW faces.",
    example: 'cube(4) -> move(0, 2, 0) -> export("out/cube.obj")',
  },
  {
    name: "sphere",
    category: "primitive",
    signature: "sphere(radius = 1.0, segments = 16, rings = 12)",
    snippet: "sphere(radius: ${1:1.0}, segments: ${2:16}, rings: ${3:12})",
    pipeable: false,
    params: [
      { name: "radius", default: "1.0", doc: "Sphere radius (> 0)" },
      { name: "segments", default: "16", doc: "Horizontal divisions (>= 3)" },
      { name: "rings", default: "12", doc: "Vertical divisions (>= 2)" },
    ],
    description: "Create a UV sphere centered at the origin.",
    example: "sphere(radius: 1.5, segments: 24, rings: 16)",
  },
  {
    name: "cylinder",
    category: "primitive",
    signature: "cylinder(radius = 1.0, height = 2.0, segments = 24, radius_top = null)",
    snippet: "cylinder(radius: ${1:1.0}, height: ${2:2.0}, segments: ${3:24})",
    pipeable: false,
    params: [
      { name: "radius", default: "1.0", doc: "Bottom radius (>= 0)" },
      { name: "height", default: "2.0", doc: "Height along Y axis (> 0)" },
      { name: "segments", default: "24", doc: "Radial segments (>= 3)" },
      { name: "radius_top", default: "null", doc: "Optional top radius (0 = cone, null = same as radius)" },
    ],
    description: "Create a cylinder, frustum, or cone centered at the origin.",
    example: "cylinder(radius: 0.5, height: 5.0, segments: 20, radius_top: 0.4)",
  },
  {
    name: "cone",
    category: "primitive",
    signature: "cone(radius = 1.0, height = 2.0, segments = 24)",
    snippet: "cone(radius: ${1:1.0}, height: ${2:2.0}, segments: ${3:24})",
    pipeable: false,
    params: [
      { name: "radius", default: "1.0", doc: "Base radius (> 0)" },
      { name: "height", default: "2.0", doc: "Cone height (> 0)" },
      { name: "segments", default: "24", doc: "Radial segments (>= 3)" },
    ],
    description: "Create an upward-pointing cone centered at the origin.",
    example: "cone(radius: 1.2, height: 3.0, segments: 24)",
  },
  {
    name: "pyramid",
    category: "primitive",
    signature: "pyramid(base = 1.0, height = 1.0, sides = 4)",
    snippet: "pyramid(base: ${1:2.0}, height: ${2:2.0}, sides: ${3:4})",
    pipeable: false,
    params: [
      { name: "base", default: "1.0", doc: "Base edge length (> 0)" },
      { name: "height", default: "1.0", doc: "Height along Y axis (> 0)" },
      { name: "sides", default: "4", doc: "Number of base sides (>= 3)" },
    ],
    description: "Create an n-sided pyramid (sides = 4 gives an axis-aligned square base).",
    example: "pyramid(base: 7.5, height: 3.5, sides: 4)",
  },
  {
    name: "plane",
    category: "primitive",
    signature: "plane(width = 1.0, depth = 1.0, subdivisions = 1)",
    snippet: "plane(width: ${1:10.0}, depth: ${2:10.0}, subdivisions: ${3:4})",
    pipeable: false,
    params: [
      { name: "width", default: "1.0", doc: "Size along X axis (> 0)" },
      { name: "depth", default: "1.0", doc: "Size along Z axis (> 0)" },
      { name: "subdivisions", default: "1", doc: "Grid divisions per axis (>= 1)" },
    ],
    description: "Create a horizontal XZ plane at y = 0 facing +Y.",
    example: "plane(16, 16, subdivisions: 4)",
  },

  // ---- 3D Transforms & Scene ----
  {
    name: "move",
    category: "transform",
    signature: "move(mesh, x = 0, y = 0, z = 0)",
    snippet: "move(${1:mesh}, ${2:0}, ${3:0}, ${4:0})",
    pipeSnippet: "move(${1:0}, ${2:0}, ${3:0})",
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Target Mesh (auto-filled when piped)" },
      { name: "x", default: "0", doc: "Offset along X" },
      { name: "y", default: "0", doc: "Offset along Y" },
      { name: "z", default: "0", doc: "Offset along Z" },
    ],
    description: "Translate a Mesh without mutating the original.",
    example: "cube(2) -> move(0, 1, 0)",
  },
  {
    name: "translate",
    category: "transform",
    signature: "translate(mesh, x = 0, y = 0, z = 0)",
    snippet: "translate(${1:mesh}, ${2:0}, ${3:0}, ${4:0})",
    pipeSnippet: "translate(${1:0}, ${2:0}, ${3:0})",
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Target Mesh (auto-filled when piped)" },
      { name: "x", default: "0", doc: "Offset along X" },
      { name: "y", default: "0", doc: "Offset along Y" },
      { name: "z", default: "0", doc: "Offset along Z" },
    ],
    description: "Alias for move().",
    example: "cube(2) -> translate(4, 0, 0)",
  },
  {
    name: "rotate",
    category: "transform",
    signature: "rotate(mesh, x = 0, y = 0, z = 0)",
    snippet: "rotate(${1:mesh}, ${2:0}, ${3:0}, ${4:0})",
    pipeSnippet: "rotate(${1:0}, ${2:0}, ${3:0})",
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Target Mesh (auto-filled when piped)" },
      { name: "x", default: "0", doc: "Rotation around X (degrees)" },
      { name: "y", default: "0", doc: "Rotation around Y (degrees)" },
      { name: "z", default: "0", doc: "Rotation around Z (degrees)" },
    ],
    description: "Rotate a Mesh around X, then Y, then Z axes (in degrees).",
    example: "cube(2) -> rotate(0, 45, 0)",
  },
  {
    name: "scale",
    category: "transform",
    signature: "scale(mesh, x = 1, y = null, z = null)",
    snippet: "scale(${1:mesh}, ${2:1}, ${3:1}, ${4:1})",
    pipeSnippet: "scale(${1:1}, ${2:1}, ${3:1})",
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Target Mesh (auto-filled when piped)" },
      { name: "x", default: "1", doc: "Uniform scale or X scale factor" },
      { name: "y", default: "null", doc: "Optional Y scale factor" },
      { name: "z", default: "null", doc: "Optional Z scale factor" },
    ],
    description: "Scale a Mesh (single factor = uniform; negative scale flips winding automatically).",
    example: "sphere(1) -> scale(1, 1.5, 1)",
  },
  {
    name: "name",
    category: "scene",
    signature: "name(mesh, label)",
    snippet: 'name(${1:mesh}, "${2:object}")',
    pipeSnippet: 'name("${1:object}")',
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Target Mesh (auto-filled when piped)" },
      { name: "label", default: '""', doc: "Object name written as `o <label>` in .obj" },
    ],
    description: "Assign an object name to a Mesh (or prefix all parts in a multi-part Mesh).",
    example: 'cube(2) -> name("wall")',
  },
  {
    name: "color",
    category: "scene",
    signature: 'color(mesh, value) | color(mesh, r, g, b)',
    snippet: 'color(${1:mesh}, "${2:#F5CD30}")',
    pipeSnippet: 'color("${1:#F5CD30}")',
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Target Mesh (auto-filled when piped)" },
      { name: "hex", default: '"#F5CD30"', doc: "Hex color ('#RRGGBB' / '#RGB') or named color" },
    ],
    description: "Apply an sRGB color/material (hex, color name, or RGB 0..1 / 0..255). Exported to .glb, .gltf, .obj+.mtl, .ply, .usda, .x3d, and .scad.",
    example: 'cube(2):\n    color("#F5CD30")',
  },
  {
    name: "material",
    category: "scene",
    signature: "material(mesh, path, scale = 1.0, repeat_x = null, repeat_y = null)",
    snippet: 'material(${1:mesh}, "${2:textures/stone.png}")',
    pipeSnippet: 'material("${1:textures/stone.png}")',
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Target Mesh (auto-filled when piped)" },
      { name: "path", default: '"textures/stone.png"', doc: "Image file path (.png, .jpg, .webp, .bmp, .gif)" },
      { name: "scale", default: "1.0", doc: "Uniform UV tiling scale (> 0)" },
      { name: "repeat_x", default: "null", doc: "Optional horizontal UV repeat" },
      { name: "repeat_y", default: "null", doc: "Optional vertical UV repeat" },
    ],
    description: "Apply an image-based texture material with automatic box UV projection. Exported to .glb, .gltf, .obj+.mtl, .x3d, and previewed in NodeLang 3D Studio.",
    example: 'cube(2):\n    material("textures/stone.png", scale: 2.0)',
  },
  {
    name: "merge",
    category: "scene",
    signature: "merge(...items)",
    snippet: "merge(${1:a}, ${2:b})",
    pipeSnippet: "merge(${1:other})",
    pipeable: true,
    params: [
      { name: "items", default: null, doc: "Meshes or nested lists of Meshes" },
    ],
    description: "Combine multiple Meshes (or lists of Meshes) into one scene Mesh.",
    example: 'merge(ground, wall, roof) -> export("out/house.obj")',
  },
  {
    name: "group",
    category: "scene",
    signature: "group(label, ...items)",
    snippet: 'group("${1:group_name}", ${2:a}, ${3:b})',
    pipeable: false,
    params: [
      { name: "label", default: null, doc: "Group name prefix" },
      { name: "items", default: null, doc: "Meshes or lists of Meshes" },
    ],
    description: "Merge multiple Meshes and rename them under a shared label.",
    example: 'group("pillar", base, shaft, cap)',
  },
  {
    name: "export",
    category: "scene",
    signature: 'export(target, filename = "output.obj", format = null)',
    snippet: 'export(${1:mesh}, "out/${2:model}.${3|obj,glb,gltf,stl,ply,3mf,dae,usda,off,x3d,dxf,scad,xyz|}")',
    pipeSnippet: 'export("out/${1:model}.${2|obj,glb,gltf,stl,ply,3mf,dae,usda,off,x3d,dxf,scad,xyz|}")',
    pipeable: true,
    params: [
      { name: "target", default: null, doc: "Mesh or list of Meshes (auto-filled when piped)" },
      { name: "filename", default: '"output.obj"', doc: "Output path (.obj, .glb, .gltf, .stl, .ply, .3mf, .dae, .usda, .off, .x3d, .dxf, .scad, .xyz)" },
      { name: "format", default: "null", doc: 'Optional explicit format override (e.g. "stl_ascii")' },
    ],
    description: "Export a Mesh to 13 native 3D formats (auto-detected by extension) and return the Mesh.",
    example: 'cube(4):\n    export("out/cube.glb")',
  },
  {
    name: "load",
    category: "scene",
    signature: "load(filename)",
    snippet: 'load("${1:model.obj}")',
    pipeable: false,
    params: [
      { name: "filename", default: null, doc: "Input mesh path (.obj, .stl binary/ASCII, .off, .ply)" },
    ],
    description: "Load an existing 3D mesh from disk (.obj, .stl, .off, or .ply).",
    example: 'create m = load("models/part.stl"):\n    export("out/part.glb")',
  },
  {
    name: "info",
    category: "scene",
    signature: "info(mesh)",
    snippet: "info(${1:mesh})",
    pipeSnippet: "info()",
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Target Mesh (auto-filled when piped)" },
    ],
    description: "Print object, vertex, face counts and bounding box, then return the Mesh.",
    example: "cube(4) -> info()",
  },
  {
    name: "template",
    category: "scene",
    signature: 'template(...items) | template("name", ...items)',
    snippet: "template(${1:mesh})",
    pipeSnippet: "template()",
    pipeable: true,
    params: [{ name: "items", default: null, doc: "Meshes or lists of Meshes" }],
    description: "Define a reusable 3D template exportable with pub(True) and import().",
    example: "pub(True)\ntemplate(dirt, grass)",
  },
  {
    name: "pub",
    category: "scene",
    signature: "pub(True | False)",
    snippet: "pub(${1|True,False|})",
    pipeSnippet: "pub(${1|True,False|})",
    pipeable: true,
    params: [{ name: "flag", default: "True", doc: "True to publish template, False to keep private" }],
    description: "Mark the current .node file's templates as public so other files can import() them.",
    example: "pub(True)",
  },
  {
    name: "import",
    category: "scene",
    signature: "import(name, template_name = null)",
    snippet: 'import("${1:dirt_block}")',
    pipeable: false,
    params: [
      { name: "name", default: null, doc: "Template name or relative path" },
      { name: "template_name", default: "null", doc: "Optional named template inside the file" },
    ],
    description: "Import a published template (pub(True)) from another .node file.",
    example: 'create blok = import("dirt_block")',
  },
  {
    name: "clone",
    category: "scene",
    signature: "clone(target, count = 1, area = expand, ...)",
    snippet: "clone(${1:obj})",
    pipeSnippet: "clone(${1:9})",
    pipeable: true,
    params: [
      { name: "target", default: null, doc: "Mesh or list of Meshes" },
      { name: "count", default: "1", doc: "Number of non-overlapping instances" },
      { name: "area", default: "expand", doc: "Layout area type" },
    ],
    description: "Clone a Mesh without bounding-box overlap; combine with count(n) and area(type).",
    example: "clone(blok):\n    count(25)\n    area(expand)",
  },
  {
    name: "count",
    category: "scene",
    signature: "count(mesh, n)",
    snippet: "count(${1:mesh}, ${2:9})",
    pipeSnippet: "count(${1:9})",
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Target Mesh (auto-filled when piped)" },
      { name: "n", default: "1", doc: "Clone count (>= 1)" },
    ],
    description: "Set clone instance count in a clone() pipeline.",
    example: "clone(blok):\n    count(25)\n    area(expand)",
  },
  {
    name: "area",
    category: "scene",
    signature: "area(mesh, type = expand, ...opts)",
    snippet: "area(${1:mesh}, ${2|expand,grid,line,stack,wall,circle,spiral,hex,scatter,terrain,cube_grid|})",
    pipeSnippet: "area(${1|expand,grid,line,stack,wall,circle,spiral,hex,scatter,terrain,cube_grid|})",
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Target Mesh (auto-filled when piped)" },
      { name: "type", default: "expand", doc: "expand, grid, line, stack, wall, circle, spiral, hex, scatter, terrain, cube_grid" },
    ],
    description: "Arrange cloned objects in a non-overlapping area layout.",
    example: "clone(blok):\n    count(16)\n    area(terrain)",
  },
  { name: "expand", category: "constant", signature: "expand: string", snippet: "expand", pipeable: false, params: [], description: "Outward square-spiral XZ flood fill (flush like dirt blocks).", example: "area(expand)" },
  { name: "grid", category: "constant", signature: "grid: string", snippet: "grid", pipeable: false, params: [], description: "Centered rectangular XZ grid.", example: "area(grid, cols: 5)" },
  { name: "line", category: "constant", signature: "line: string", snippet: "line", pipeable: false, params: [], description: "Centered straight line along axis x, y, or z.", example: 'area(line, axis: "x")' },
  { name: "stack", category: "constant", signature: "stack: string", snippet: "stack", pipeable: false, params: [], description: "Vertical tower stacked along +Y.", example: "area(stack)" },
  { name: "wall", category: "constant", signature: "wall: string", snippet: "wall", pipeable: false, params: [], description: "Vertical XY wall (supports stagger: true).", example: "area(wall, stagger: true)" },
  { name: "circle", category: "constant", signature: "circle: string", snippet: "circle", pipeable: false, params: [], description: "Non-overlapping XZ circle.", example: "area(circle, face_center: true)" },
  { name: "spiral", category: "constant", signature: "spiral: string", snippet: "spiral", pipeable: false, params: [], description: "Outward non-overlapping XZ spiral.", example: "area(spiral)" },
  { name: "hex", category: "constant", signature: "hex: string", snippet: "hex", pipeable: false, params: [], description: "Hexagonal axial rings on XZ.", example: "area(hex)" },
  { name: "scatter", category: "constant", signature: "scatter: string", snippet: "scatter", pipeable: false, params: [], description: "Deterministic random non-overlapping XZ scatter.", example: "area(scatter, seed: 7)" },
  { name: "terrain", category: "constant", signature: "terrain: string", snippet: "terrain", pipeable: false, params: [], description: "Spreading XZ blocks with organic height layers.", example: "area(terrain, layers: 4)" },
  { name: "cube_grid", category: "constant", signature: "cube_grid: string", snippet: "cube_grid", pipeable: false, params: [], description: "3D cubic lattice.", example: "area(cube_grid)" },

  // ---- Math ----
  {
    name: "sin",
    category: "math",
    signature: "sin(x)",
    snippet: "sin(${1:x})",
    pipeable: false,
    params: [{ name: "x", default: null, doc: "Angle in radians" }],
    description: "Return sine of x (in radians).",
    example: "sin(rad(90))",
  },
  {
    name: "cos",
    category: "math",
    signature: "cos(x)",
    snippet: "cos(${1:x})",
    pipeable: false,
    params: [{ name: "x", default: null, doc: "Angle in radians" }],
    description: "Return cosine of x (in radians).",
    example: "cos(rad(60))",
  },
  {
    name: "tan",
    category: "math",
    signature: "tan(x)",
    snippet: "tan(${1:x})",
    pipeable: false,
    params: [{ name: "x", default: null, doc: "Angle in radians" }],
    description: "Return tangent of x (in radians).",
    example: "tan(rad(45))",
  },
  {
    name: "sqrt",
    category: "math",
    signature: "sqrt(x)",
    snippet: "sqrt(${1:x})",
    pipeable: false,
    params: [{ name: "x", default: null, doc: "Non-negative number" }],
    description: "Return square root of x.",
    example: "sqrt(9)",
  },
  {
    name: "abs",
    category: "math",
    signature: "abs(x)",
    snippet: "abs(${1:x})",
    pipeable: false,
    params: [{ name: "x", default: null, doc: "Numeric value" }],
    description: "Return absolute value of x.",
    example: "abs(-3.5)",
  },
  {
    name: "min",
    category: "math",
    signature: "min(...values)",
    snippet: "min(${1:a}, ${2:b})",
    pipeable: false,
    params: [{ name: "values", default: null, doc: "One or more comparable values" }],
    description: "Return the smallest value.",
    example: "min(2, 5, 1)",
  },
  {
    name: "max",
    category: "math",
    signature: "max(...values)",
    snippet: "max(${1:a}, ${2:b})",
    pipeable: false,
    params: [{ name: "values", default: null, doc: "One or more comparable values" }],
    description: "Return the largest value.",
    example: "max(2, 5, 1)",
  },
  {
    name: "floor",
    category: "math",
    signature: "floor(x)",
    snippet: "floor(${1:x})",
    pipeable: false,
    params: [{ name: "x", default: null, doc: "Numeric value" }],
    description: "Round down to the nearest integer.",
    example: "floor(2.8)",
  },
  {
    name: "ceil",
    category: "math",
    signature: "ceil(x)",
    snippet: "ceil(${1:x})",
    pipeable: false,
    params: [{ name: "x", default: null, doc: "Numeric value" }],
    description: "Round up to the nearest integer.",
    example: "ceil(2.2)",
  },
  {
    name: "round",
    category: "math",
    signature: "round(x, digits = 0)",
    snippet: "round(${1:x})",
    pipeable: false,
    params: [
      { name: "x", default: null, doc: "Numeric value" },
      { name: "digits", default: "0", doc: "Optional decimal digits" },
    ],
    description: "Round a number to the nearest integer or given number of digits.",
    example: "round(3.14159, 2)",
  },
  {
    name: "pow",
    category: "math",
    signature: "pow(base, exponent)",
    snippet: "pow(${1:base}, ${2:exp})",
    pipeable: false,
    params: [
      { name: "base", default: null, doc: "Base number" },
      { name: "exponent", default: null, doc: "Exponent" },
    ],
    description: "Raise base to the power of exponent.",
    example: "pow(2, 3)",
  },
  {
    name: "rad",
    category: "math",
    signature: "rad(degrees)",
    snippet: "rad(${1:degrees})",
    pipeable: false,
    params: [{ name: "degrees", default: null, doc: "Angle in degrees" }],
    description: "Convert degrees to radians.",
    example: "let r = rad(90)",
  },
  {
    name: "deg",
    category: "math",
    signature: "deg(radians)",
    snippet: "deg(${1:radians})",
    pipeable: false,
    params: [{ name: "radians", default: null, doc: "Angle in radians" }],
    description: "Convert radians to degrees.",
    example: "let d = deg(PI)",
  },

  // ---- Utilities ----
  {
    name: "print",
    category: "util",
    signature: "print(...args)",
    snippet: "print(${1:value})",
    pipeable: false,
    params: [{ name: "args", default: null, doc: "Values to print" }],
    description: "Print values to stdout separated by spaces.",
    example: 'print("done", 42)',
  },
  {
    name: "str",
    category: "util",
    signature: "str(value)",
    snippet: "str(${1:value})",
    pipeable: false,
    params: [{ name: "value", default: null, doc: "Value to format" }],
    description: "Convert any value to a string.",
    example: '"pilar_" + str(i + 1)',
  },
  {
    name: "int",
    category: "util",
    signature: "int(value)",
    snippet: "int(${1:value})",
    pipeable: false,
    params: [{ name: "value", default: null, doc: "Value to convert" }],
    description: "Convert a value to an integer.",
    example: "int(3.9)",
  },
  {
    name: "float",
    category: "util",
    signature: "float(value)",
    snippet: "float(${1:value})",
    pipeable: false,
    params: [{ name: "value", default: null, doc: "Value to convert" }],
    description: "Convert a value to a floating-point number.",
    example: "float(3)",
  },
  {
    name: "len",
    category: "util",
    signature: "len(target)",
    snippet: "len(${1:items})",
    pipeable: false,
    params: [{ name: "target", default: null, doc: "List, string, or Mesh" }],
    description: "Return the length of a list/string or part count of a Mesh.",
    example: "len(parts)",
  },
  {
    name: "push",
    category: "util",
    signature: "push(list, item)",
    snippet: "push(${1:list}, ${2:item})",
    pipeable: false,
    params: [
      { name: "list", default: null, doc: "Target list" },
      { name: "item", default: null, doc: "Item to append" },
    ],
    description: "Append an item to a list and return the list.",
    example: "push(parts, pillar)",
  },
  {
    name: "range",
    category: "util",
    signature: "range(start, end, step = 1)",
    snippet: "range(${1:0}, ${2:6})",
    pipeable: false,
    params: [
      { name: "start", default: null, doc: "Start integer (or stop if 1 arg)" },
      { name: "end", default: null, doc: "Exclusive end integer" },
      { name: "step", default: "1", doc: "Step size" },
    ],
    description: "Generate a list of integers.",
    example: "range(0, 10, 2)",
  },
];

const BUILTIN_MAP = new Map(BUILTINS.map((b) => [b.name, b]));

const KEYWORDS = [
  { name: "create", snippet: "create ${1:name} = ${2:cube(2)}:\n    $0", detail: "Create variable or 3D object pipeline" },
  { name: "let", snippet: "let ${1:name} = ${2:value}", detail: "Declare variable" },
  { name: "fn", snippet: "fn ${1:name}(${2:}) {\n  $0\n}", detail: "Declare function" },
  { name: "return", snippet: "return ${1:value}", detail: "Return from function" },
  { name: "if", snippet: "if ${1:condition} {\n  $0\n}", detail: "Conditional branch" },
  { name: "else", snippet: "else {\n  $0\n}", detail: "Alternative branch" },
  { name: "for", snippet: "for ${1:i} in ${2:0}..${3:6} {\n  $0\n}", detail: "For loop" },
  { name: "in", snippet: "in", detail: "Loop iterable keyword" },
  { name: "true", snippet: "true", detail: "Boolean true" },
  { name: "false", snippet: "false", detail: "Boolean false" },
  { name: "True", snippet: "True", detail: "Boolean true (alias)" },
  { name: "False", snippet: "False", detail: "Boolean false (alias)" },
  { name: "null", snippet: "null", detail: "Null value" },
];

/**
 * Strip comments and string literal contents while preserving length/newlines
 * so simple regex scans never trigger on commented-out code or strings.
 */
function stripCommentsAndStrings(text) {
  let out = "";
  let i = 0;
  const n = text.length;
  while (i < n) {
    const ch = text[i];
    const next = i + 1 < n ? text[i + 1] : "";
    if (ch === '"') {
      out += " ";
      i += 1;
      while (i < n) {
        if (text[i] === "\\" && i + 1 < n) {
          out += "  ";
          i += 2;
          continue;
        }
        const c = text[i];
        out += c === "\n" ? "\n" : " ";
        i += 1;
        if (c === '"') break;
      }
      continue;
    }
    if (ch === "#" || (ch === "/" && next === "/")) {
      while (i < n && text[i] !== "\n") {
        out += " ";
        i += 1;
      }
      continue;
    }
    if (ch === "/" && next === "*") {
      out += "  ";
      i += 2;
      while (i < n) {
        if (text[i] === "*" && i + 1 < n && text[i + 1] === "/") {
          out += "  ";
          i += 2;
          break;
        }
        out += text[i] === "\n" ? "\n" : " ";
        i += 1;
      }
      continue;
    }
    out += ch;
    i += 1;
  }
  return out;
}

function visualIndent(line) {
  let col = 0;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === " ") col += 1;
    else if (ch === "\t") col += 4 - (col % 4);
    else break;
  }
  return col;
}

function lineEndsWithBlockColon(rawLine) {
  // Strip inline // or # comments outside strings
  let inString = false;
  let cleaned = "";
  for (let i = 0; i < rawLine.length; i += 1) {
    const ch = rawLine[i];
    const next = i + 1 < rawLine.length ? rawLine[i + 1] : "";
    if (inString) {
      cleaned += ch;
      if (ch === "\\" && i + 1 < rawLine.length) {
        cleaned += next;
        i += 1;
        continue;
      }
      if (ch === '"') inString = false;
      continue;
    }
    if (ch === '"') {
      inString = true;
      cleaned += ch;
    } else if (ch === "#" || (ch === "/" && next === "/")) {
      break;
    } else {
      cleaned += ch;
    }
  }
  return cleaned.trimEnd().endsWith(":");
}

/**
 * Return true when the cursor sits on a line indented under a `...:` pipeline header
 * with only leading whitespace and an optional partial identifier before the cursor.
 */
function isIndentedPipeContext(textBeforeCursor) {
  const lines = textBeforeCursor.split(/\r?\n/);
  if (lines.length < 2) return false;
  const currentLine = lines[lines.length - 1];
  if (!/^\s*[A-Za-z_]*$/.test(currentLine)) return false;

  const currentIndent = visualIndent(currentLine);
  if (currentIndent === 0) return false;

  for (let i = lines.length - 2; i >= 0; i -= 1) {
    const line = lines[i];
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("//") || trimmed.startsWith("#")) {
      continue;
    }
    const lineIndent = visualIndent(line);
    if (lineIndent >= currentIndent) {
      continue;
    }
    return lineEndsWithBlockColon(line);
  }
  return false;
}

const EXPORT_EXTENSIONS = [
  { ext: "obj", detail: "Wavefront OBJ (multi-object ASCII)" },
  { ext: "glb", detail: "glTF 2.0 Binary (Blender / Unity / Web)" },
  { ext: "gltf", detail: "glTF 2.0 JSON (embedded base64 buffer)" },
  { ext: "stl", detail: "STL Binary (3D printing default)" },
  { ext: "ply", detail: "PLY ASCII 1.0 (Stanford Polygon)" },
  { ext: "3mf", detail: "3MF (modern 3D printing ZIP/XML)" },
  { ext: "dae", detail: "COLLADA 1.4.1 XML" },
  { ext: "usda", detail: "OpenUSD ASCII (#usda 1.0)" },
  { ext: "off", detail: "Geomview OFF ASCII" },
  { ext: "x3d", detail: "X3D 3.3 Interchange XML" },
  { ext: "dxf", detail: "AutoCAD ASCII DXF (3DFACE)" },
  { ext: "scad", detail: "OpenSCAD polyhedron script" },
  { ext: "xyz", detail: "XYZ ASCII point cloud" },
];

/**
 * Return true when the cursor sits inside the filename string literal of `export("...`
 * right after a dot (e.g. `export("out/model.` or `export("out/model.g`).
 */
function isExportStringContext(linePrefix) {
  return /\bexport\s*\(\s*(?:[^,"']*,\s*)?"[^"]*\.([A-Za-z0-9]*)$/.test(linePrefix);
}

/**
 * Return true when the cursor sits directly after a pipe operator (`->` or `|>`),
 * optionally followed by whitespace and a partial identifier.
 */
function isPipeContext(linePrefix) {
  return /(?:->|\|>)\s*[A-Za-z_]*$/.test(linePrefix);
}

/**
 * Find the innermost unclosed function call before the cursor, counting
 * top-level commas for `argIndex` and detecting whether it is piped.
 */
function findEnclosingCall(textBeforeCursor) {
  let parenDepth = 0;
  let bracketDepth = 0;
  let commaCount = 0;
  let inString = false;

  // Walk backwards carefully; first mask comments/strings for reliable scanning.
  const masked = stripCommentsAndStrings(textBeforeCursor);
  // Check if cursor itself is inside an unclosed string literal on the raw text.
  for (let k = 0; k < textBeforeCursor.length; k += 1) {
    const ch = textBeforeCursor[k];
    if (inString) {
      if (ch === "\\" && k + 1 < textBeforeCursor.length) {
        k += 1;
        continue;
      }
      if (ch === '"') inString = false;
    } else if (ch === '"') {
      inString = true;
    }
  }
  if (inString) return null;

  for (let i = masked.length - 1; i >= 0; i -= 1) {
    const ch = masked[i];
    if (ch === ")") {
      parenDepth += 1;
    } else if (ch === "(") {
      if (parenDepth === 0 && bracketDepth === 0) {
        const beforeParen = masked.slice(0, i);
        const match = beforeParen.match(/([A-Za-z_][A-Za-z0-9_]*)\s*$/);
        if (!match) return null;
        const name = match[1];
        const beforeIdent = beforeParen.slice(0, match.index);
        let isPiped = /(?:->|\|>)\s*$/.test(beforeIdent);
        if (!isPiped) {
          // Check if the call sits on an indented line under a `...:` pipeline header
          const lastNl = beforeIdent.lastIndexOf("\n");
          const lineBeforeCall = beforeIdent.slice(lastNl + 1);
          if (/^\s+$/.test(lineBeforeCall)) {
            isPiped = isIndentedPipeContext(beforeParen);
          }
        }
        return { name, argIndex: commaCount, isPiped };
      }
      if (parenDepth > 0) parenDepth -= 1;
    } else if (ch === "]") {
      bracketDepth += 1;
    } else if (ch === "[") {
      if (bracketDepth > 0) bracketDepth -= 1;
    } else if (ch === "," && parenDepth === 0 && bracketDepth === 0) {
      commaCount += 1;
    }
  }
  return null;
}

/**
 * Extract user-declared variables (`let`, `for`) and functions (`fn`) from document text.
 */
function extractDocumentSymbols(documentText) {
  const cleaned = stripCommentsAndStrings(documentText);
  const vars = new Set();
  const fnMap = new Map();

  let m;
  const declRe = /\b(?:create|let)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=/g;
  while ((m = declRe.exec(cleaned)) !== null) {
    vars.add(m[1]);
  }

  const forRe = /\bfor\s+([A-Za-z_][A-Za-z0-9_]*)\s+in\b/g;
  while ((m = forRe.exec(cleaned)) !== null) {
    vars.add(m[1]);
  }

  const fnRe = /\bfn\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)/g;
  while ((m = fnRe.exec(documentText)) !== null) {
    const startIdx = m.index;
    // Skip matches inside comments/strings by checking the masked copy
    if (cleaned.slice(startIdx, startIdx + 2) !== "fn") continue;
    const name = m[1];
    const rawParams = m[2].trim();
    const params = rawParams
      ? rawParams.split(",").map((p) => {
          const eqIdx = p.indexOf("=");
          if (eqIdx === -1) {
            return { name: p.trim(), default: null, doc: "Parameter" };
          }
          return {
            name: p.slice(0, eqIdx).trim(),
            default: p.slice(eqIdx + 1).trim(),
            doc: "Parameter",
          };
        }).filter((p) => p.name.length > 0)
      : [];
    fnMap.set(name, {
      name,
      params,
      signature: `${name}(${rawParams})`,
    });
  }

  return {
    vars: Array.from(vars).sort(),
    functions: Array.from(fnMap.values()),
  };
}

module.exports = {
  BUILTINS,
  BUILTIN_MAP,
  KEYWORDS,
  EXPORT_EXTENSIONS,
  stripCommentsAndStrings,
  isPipeContext,
  isIndentedPipeContext,
  isExportStringContext,
  findEnclosingCall,
  extractDocumentSymbols,
};
