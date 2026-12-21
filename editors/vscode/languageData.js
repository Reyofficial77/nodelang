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
    name: "println",
    category: "util",
    signature: "println(...values)",
    snippet: 'println("${1:Hello world}")',
    pipeable: false,
    params: [{ name: "values", default: null, doc: "Values to print" }],
    description: "Print values to console followed by a newline.",
    example: 'println("Hello world")',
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

// ---- Node Rust / Node Script (.ns, .nodest) extensions ----
const NODERUST_EXTRA_BUILTINS = [
  {
    name: "capsule",
    category: "primitive",
    signature: "capsule(radius = 0.5, height = 1.0, segments = 16, rings = 6)",
    snippet: "capsule(${1:0.5}, ${2:1.0}, ${3:16}, ${4:6})",
    pipeable: false,
    params: [
      { name: "radius", default: "0.5", doc: "Capsule radius (> 0)" },
      { name: "height", default: "1.0", doc: "Cylinder body height" },
      { name: "segments", default: "16", doc: "Radial segments" },
      { name: "rings", default: "6", doc: "Hemisphere rings" },
    ],
    description: "Create a 3D capsule primitive (ideal for character limbs & game colliders).",
    example: "create leg = capsule(0.26, 1.1, 12, 4)",
  },
  {
    name: "torus",
    category: "primitive",
    signature: "torus(major = 1.5, minor = 0.4, segments = 24, tube_segments = 12)",
    snippet: "torus(${1:1.5}, ${2:0.4}, ${3:24}, ${4:12})",
    pipeable: false,
    params: [
      { name: "major", default: "1.5", doc: "Outer ring radius" },
      { name: "minor", default: "0.4", doc: "Tube radius" },
      { name: "segments", default: "24", doc: "Ring segments" },
      { name: "tube_segments", default: "12", doc: "Tube segments" },
    ],
    description: "Create a 3D torus ring primitive.",
    example: "create ring = torus(1.2, 0.35, 24, 14)",
  },
  {
    name: "rig",
    category: "scene",
    signature: 'rig(name = "rig")',
    snippet: 'rig("${1:hero_rig}")',
    pipeable: false,
    params: [{ name: "name", default: '"rig"', doc: "Skeleton rig name" }],
    description: "Create a new hierarchical skeleton rig for character/object rigging.",
    example: 'create skel = rig("hero_rig"):\n    add_bone("hips", null, 0, 1.6, 0, 0.6)',
  },
  {
    name: "add_bone",
    category: "scene",
    signature: "add_bone(rig, name, parent = null, x = 0, y = 0, z = 0, length = 1.0)",
    snippet: 'add_bone("${1:bone}", ${2:null}, ${3:0}, ${4:1.0}, ${5:0}, ${6:1.0})',
    pipeSnippet: 'add_bone("${1:bone}", ${2:null}, ${3:0}, ${4:1.0}, ${5:0}, ${6:1.0})',
    pipeable: true,
    params: [
      { name: "rig", default: null, doc: "Target Rig" },
      { name: "name", default: null, doc: "Unique bone name" },
      { name: "parent", default: "null", doc: "Parent bone name (or null for root)" },
      { name: "x", default: "0", doc: "Local X rest offset" },
      { name: "y", default: "0", doc: "Local Y rest offset" },
      { name: "z", default: "0", doc: "Local Z rest offset" },
      { name: "length", default: "1.0", doc: "Bone length" },
    ],
    description: "Add a bone to a hierarchical skeleton rig.",
    example: 'add_bone("spine", "hips", 0, 0.8, 0, 1.0)',
  },
  {
    name: "bind_rig",
    category: "scene",
    signature: "bind_rig(mesh, rig)",
    snippet: "bind_rig(${1:body}, ${2:skel})",
    pipeSnippet: "bind_rig(${1:skel})",
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Mesh to auto-skin" },
      { name: "rig", default: null, doc: "Skeleton Rig" },
    ],
    description: "Auto-skin mesh vertices to the top-4 nearest bones using inverse-distance-squared falloff.",
    example: "create hero = bind_rig(body, skel)",
  },
  {
    name: "pose_bone",
    category: "scene",
    signature: "pose_bone(mesh, rig, bone, rx = 0, ry = 0, rz = 0)",
    snippet: 'pose_bone(${1:mesh}, ${2:skel}, "${3:arm_r}", ${4:0}, ${5:0}, ${6:45})',
    pipeSnippet: 'pose_bone(${1:skel}, "${2:arm_r}", ${3:0}, ${4:0}, ${5:45})',
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Skinned Mesh" },
      { name: "rig", default: null, doc: "Skeleton Rig" },
      { name: "bone", default: null, doc: "Bone name" },
      { name: "rx", default: "0", doc: "Rotation X (deg)" },
      { name: "ry", default: "0", doc: "Rotation Y (deg)" },
      { name: "rz", default: "0", doc: "Rotation Z (deg)" },
    ],
    description: "Deform a skinned mesh by rotating a single bone via CPU Linear Blend Skinning.",
    example: 'pose_bone(hero, skel, "arm_r", 0, 0, 45)',
  },
  {
    name: "deform",
    category: "scene",
    signature: "deform(mesh, rig, clip, time = 0.0)",
    snippet: "deform(${1:hero}, ${2:skel}, ${3:wave}, ${4:0.5})",
    pipeSnippet: "deform(${1:skel}, ${2:wave}, ${3:0.5})",
    pipeable: true,
    params: [
      { name: "mesh", default: null, doc: "Skinned Mesh" },
      { name: "rig", default: null, doc: "Skeleton Rig" },
      { name: "clip", default: null, doc: "AnimationClip" },
      { name: "time", default: "0.0", doc: "Sample time (seconds)" },
    ],
    description: "Sample an animation clip at time `t` and apply CPU Linear Blend Skinning.",
    example: "create frame = deform(hero, skel, wave, 0.5)",
  },
  {
    name: "clip",
    category: "scene",
    signature: 'clip(name = "clip", fps = 30, duration = 2.0, looping = true)',
    snippet: 'clip("${1:wave}", fps: ${2:30}, duration: ${3:2.0}, looping: ${4:true})',
    pipeable: false,
    params: [
      { name: "name", default: '"clip"', doc: "Clip name" },
      { name: "fps", default: "30", doc: "Frames per second" },
      { name: "duration", default: "2.0", doc: "Duration in seconds" },
      { name: "looping", default: "true", doc: "Loop playback" },
    ],
    description: "Create a keyframe animation clip for bones, objects, or cameras.",
    example: 'create wave = clip("wave", fps: 30, duration: 2.0)',
  },
  {
    name: "keyframe",
    category: "scene",
    signature: 'keyframe(clip, target, prop, time, x = 0, y = 0, z = 0, interp = "linear")',
    snippet: 'keyframe("${1:arm_r}", "${2|rotation,position,scale|}", ${3:0.5}, ${4:0}, ${5:0}, ${6:45}, "${7|smooth,linear,step|}")',
    pipeSnippet: 'keyframe("${1:arm_r}", "${2|rotation,position,scale|}", ${3:0.5}, ${4:0}, ${5:0}, ${6:45}, "${7|smooth,linear,step|}")',
    pipeable: true,
    params: [
      { name: "clip", default: null, doc: "Target AnimationClip" },
      { name: "target", default: null, doc: "Bone or node name" },
      { name: "prop", default: null, doc: "rotation | position | scale | fov" },
      { name: "time", default: null, doc: "Timestamp (seconds)" },
      { name: "x", default: "0", doc: "X value" },
      { name: "y", default: "0", doc: "Y value" },
      { name: "z", default: "0", doc: "Z value" },
      { name: "interp", default: '"linear"', doc: "step | linear | smooth" },
    ],
    description: "Add a keyframe to an animation clip.",
    example: 'keyframe("arm_r", "rotation", 0.5, 0, 0, 65, "smooth")',
  },
  {
    name: "film",
    category: "scene",
    signature: 'film(name = "film", fps = 24)',
    snippet: 'film("${1:opening}", fps: ${2:24})',
    pipeable: false,
    params: [
      { name: "name", default: '"film"', doc: "Film sequence name" },
      { name: "fps", default: "24", doc: "Film framerate" },
    ],
    description: "Create a multi-shot film camera sequence.",
    example: 'create intro = film("opening", fps: 24)',
  },
  {
    name: "add_shot",
    category: "scene",
    signature: 'add_shot(film, name, camera, start = 0.0, end = 3.0, transition = "cut")',
    snippet: 'add_shot("${1:Wide}", "${2:cam_wide}", ${3:0.0}, ${4:3.0}, "${5|cut,fade|}")',
    pipeSnippet: 'add_shot("${1:Wide}", "${2:cam_wide}", ${3:0.0}, ${4:3.0}, "${5|cut,fade|}")',
    pipeable: true,
    params: [
      { name: "film", default: null, doc: "Target FilmSequence" },
      { name: "name", default: null, doc: "Shot title" },
      { name: "camera", default: null, doc: "Camera name" },
      { name: "start", default: "0.0", doc: "Start time (seconds)" },
      { name: "end", default: "3.0", doc: "End time (seconds)" },
      { name: "transition", default: '"cut"', doc: "cut | fade" },
    ],
    description: "Add a camera shot to a film sequence.",
    example: 'add_shot("Hero Close-Up", "cam_close", 3.0, 6.0, "fade")',
  },
  {
    name: "world",
    category: "scene",
    signature: 'world(name = "world", gravity = -9.81)',
    snippet: 'world("${1:arena}", gravity: ${2:-9.81})',
    pipeable: false,
    params: [
      { name: "name", default: '"world"', doc: "World name" },
      { name: "gravity", default: "-9.81", doc: "Gravity along Y axis" },
    ],
    description: "Create a 3D game world with physics, cameras, and lights.",
    example: 'create w = world("arena", gravity: -9.81)',
  },
  {
    name: "spawn",
    category: "scene",
    signature: 'spawn(world, name, mesh = null, x = 0, y = 0, z = 0, body = "static", mass = 1.0, rig = null)',
    snippet: 'spawn("${1:entity}", ${2:cube(1)}, ${3:0}, ${4:2}, ${5:0}, "${6|static,dynamic,kinematic|}")',
    pipeSnippet: 'spawn("${1:entity}", ${2:cube(1)}, ${3:0}, ${4:2}, ${5:0}, "${6|static,dynamic,kinematic|}")',
    pipeable: true,
    params: [
      { name: "world", default: null, doc: "GameWorld" },
      { name: "name", default: null, doc: "Entity name" },
      { name: "mesh", default: "null", doc: "Mesh or mesh name" },
      { name: "x", default: "0", doc: "Initial X" },
      { name: "y", default: "0", doc: "Initial Y" },
      { name: "z", default: "0", doc: "Initial Z" },
      { name: "body", default: '"static"', doc: "static | dynamic | kinematic" },
      { name: "mass", default: "1.0", doc: "Rigid body mass" },
      { name: "rig", default: "null", doc: "Optional Rig" },
    ],
    description: "Spawn a 3D entity with AABB collider and rigid body inside a GameWorld.",
    example: 'spawn("crate", cube(1), 0, 4, 0, "dynamic", mass: 2.0)',
  },
  {
    name: "set_pos",
    category: "scene",
    signature: "set_pos(world, name, x = 0, y = 0, z = 0)",
    snippet: 'set_pos("${1:entity}", ${2:0}, ${3:1}, ${4:0})',
    pipeSnippet: 'set_pos("${1:entity}", ${2:0}, ${3:1}, ${4:0})',
    pipeable: true,
    params: [],
    description: "Set an entity's world position.",
    example: 'set_pos(w, "player", 0, 1, 2)',
  },
  {
    name: "get_pos",
    category: "scene",
    signature: "get_pos(world, name) -> [x, y, z]",
    snippet: 'get_pos(${1:w}, "${2:crate_1}")',
    pipeable: false,
    params: [],
    description: "Get an entity's current [x, y, z] position.",
    example: 'create p = get_pos(w, "crate_1")',
  },
  {
    name: "set_rot",
    category: "scene",
    signature: "set_rot(world, name, rx = 0, ry = 0, rz = 0)",
    snippet: 'set_rot("${1:entity}", ${2:0}, ${3:90}, ${4:0})',
    pipeSnippet: 'set_rot("${1:entity}", ${2:0}, ${3:90}, ${4:0})',
    pipeable: true,
    params: [],
    description: "Set an entity's Euler rotation in degrees.",
    example: 'set_rot(w, "player", 0, 90, 0)',
  },
  {
    name: "set_vel",
    category: "scene",
    signature: "set_vel(world, name, vx = 0, vy = 0, vz = 0)",
    snippet: 'set_vel("${1:entity}", ${2:0}, ${3:5}, ${4:0})',
    pipeSnippet: 'set_vel("${1:entity}", ${2:0}, ${3:5}, ${4:0})',
    pipeable: true,
    params: [],
    description: "Set a dynamic entity's linear velocity.",
    example: 'set_vel(w, "crate_1", 0, 4, 0)',
  },
  {
    name: "add_camera",
    category: "scene",
    signature: "add_camera(world, name, x = 0, y = 2, z = 6, tx = 0, ty = 0, tz = 0, fov = 60)",
    snippet: 'add_camera("${1:main_cam}", ${2:6}, ${3:4}, ${4:8}, ${5:0}, ${6:1}, ${7:0}, fov: ${8:60})',
    pipeSnippet: 'add_camera("${1:main_cam}", ${2:6}, ${3:4}, ${4:8}, ${5:0}, ${6:1}, ${7:0}, fov: ${8:60})',
    pipeable: true,
    params: [],
    description: "Add a camera node to a GameWorld or Film stage.",
    example: 'add_camera("cam_wide", 9, 5, 11, 0, 2, 0, fov: 50)',
  },
  {
    name: "add_light",
    category: "scene",
    signature: 'add_light(world, name, kind = "directional", x = 5, y = 10, z = 5, intensity = 1.0)',
    snippet: 'add_light("${1:sun}", "${2|directional,point|}", ${3:6}, ${4:10}, ${5:6}, intensity: ${6:1.4})',
    pipeSnippet: 'add_light("${1:sun}", "${2|directional,point|}", ${3:6}, ${4:10}, ${5:6}, intensity: ${6:1.4})',
    pipeable: true,
    params: [],
    description: "Add a directional or point light to a GameWorld.",
    example: 'add_light("sun", "directional", 6, 10, 6, intensity: 1.4)',
  },
  {
    name: "step_physics",
    category: "scene",
    signature: "step_physics(world, dt = 0.0167)",
    snippet: "step_physics(${1:1/60})",
    pipeSnippet: "step_physics(${1:1/60})",
    pipeable: true,
    params: [],
    description: "Advance rigid-body gravity & AABB collision solver by one step `dt`.",
    example: "w = step_physics(w, 0.016)",
  },
  {
    name: "simulate",
    category: "scene",
    signature: "simulate(world, seconds = 1.0, fps = 60)",
    snippet: "simulate(${1:w}, ${2:2.0}, fps: ${3:60})",
    pipeSnippet: "simulate(${1:2.0}, fps: ${2:60})",
    pipeable: true,
    params: [],
    description: "Run `on_start`, then step physics & call `on_update(dt)` for `seconds`.",
    example: "w = simulate(w, 2.0, fps: 60)",
  },
  {
    name: "document",
    category: "scene",
    signature: "document(...items)",
    snippet: "document(${1:hero, skel, wave})",
    pipeable: false,
    params: [],
    description: "Bundle meshes, rigs, animation clips, film sequences, and world into a `.nodest` Document.",
    example: 'document(hero, skel, wave):\n    export("out/character.nodest")',
  },
  {
    name: "save_nodest",
    category: "scene",
    signature: 'save_nodest(target, filename = "output.nodest")',
    snippet: 'save_nodest("${1:out/scene.nodest}")',
    pipeSnippet: 'save_nodest("${1:out/scene.nodest}")',
    pipeable: true,
    params: [],
    description: "Save a Mesh, World, or Document directly to `.nodest` format.",
    example: 'save_nodest(doc, "out/scene.nodest")',
  },
];

const NODERUST_BUILTINS = [...BUILTINS, ...NODERUST_EXTRA_BUILTINS];
const NODERUST_BUILTIN_MAP = new Map(NODERUST_BUILTINS.map((b) => [b.name, b]));
const NODERUST_KEYWORDS = [
  ...KEYWORDS,
  { name: "import", detail: "import <file> from <fmt> to <target.nodest>", snippet: 'import "${1:../node-lang/examples/cube.node}" from ${2:node} to "${3:out/kotak.nodest}"' },
  { name: "from", detail: "source format clause in import", snippet: "from " },
  { name: "to", detail: "destination .nodest path clause in import", snippet: "to " },
  { name: "on_start", detail: "game lifecycle hook (runs once)", snippet: "on_start {\n\t$0\n}" },
  { name: "on_update", detail: "game lifecycle hook (runs each step)", snippet: "on_update(dt) {\n\t$0\n}" },
];
const NODERUST_IMPORT_FORMATS = ["node", "obj", "glb", "gltf", "stl", "ply", "off", "nodest"];

module.exports = {
  BUILTINS,
  BUILTIN_MAP,
  KEYWORDS,
  EXPORT_EXTENSIONS,
  NODERUST_BUILTINS,
  NODERUST_BUILTIN_MAP,
  NODERUST_KEYWORDS,
  NODERUST_IMPORT_FORMATS,
  stripCommentsAndStrings,
  isPipeContext,
  isIndentedPipeContext,
  isExportStringContext,
  findEnclosingCall,
  extractDocumentSymbols,
};
