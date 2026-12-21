# NodeLang — AI Agent Guide

This is the single source of truth for AI coding agents working in this repository or writing **NodeLang (`.node`)** scripts.

## 1. Overview
- **NodeLang (`v0.1.0`)** is a pure-Python (`3.10+`, stdlib-only) custom programming language for procedural 3D modeling (`.node` files).
- **Architecture:** `Lexer → Parser → AST → Tree-Walking Interpreter → Immutable 3D Geometry Kernel → Multi-Format Exporters / Importers`, structured for a clean 1:1 port to Rust in `v1`.
- **Coordinate system:** Right-handed, **Y-up**, outward **CCW** face winding.
- **Immutability:** `Mesh` and `MeshPart` values are immutable. Transforms (`move`, `rotate`, `scale`, `name`, `color`) always return a new `Mesh`.

## 2. Exact Language Syntax

### Variables & Declarations
- Primary declaration: `create x = expr` (preferred style in examples).
- Alias: `let x = expr` (identical AST `LetStmt`).
- Reassignment: `x = new_expr` (must already be declared).
- Types: `int`, `float`, `string` (`"..."` with `\n`, `\t`, `\r`, `\"`, `\\`), `bool` (`true`, `false`), `null`, `list` (`[a, b]`), `Mesh`.
- Comments: `// line`, `# line`, `/* block */` (nested block comments supported).

### Indented Pipelines (Preferred) & Inline Pipes
Ending an expression with `:` followed by indented lines (spaces or tabs; tab stop = 4) pipes the result as the **first positional argument** into each step:

```node
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")

create kotak = cube(2):
    scale(1.0, 2.0, 1.0)
    rotate(0, 45, 0)
    move(0, 1, 0)
    color("#F5CD30")
    name("kotak")
    export("out/kotak.glb")
```

Inline/multiline arrows `->` and `|>` remain supported:
```node
cube(4) -> move(4, 4, 4) |> export("out/cube.obj")
```

### Functions, Control Flow, Operators
- **Functions:** `fn nama(a, b = 1.0) { return expr }` (parameters with defaults must come last).
- **Conditionals:** `if cond { ... } else if cond2 { ... } else { ... }` (parentheses around condition are optional).
- **Loops:**
  - Exclusive range: `for i in 0..6 { ... }` (0, 1, 2, 3, 4, 5)
  - Inclusive range: `for i in 0..=6 { ... }` (0..6)
  - List iteration: `for item in items { ... }`
- **Named arguments:** `func(pos, key: val)` or `func(pos, key = val)`. Positional arguments cannot follow named arguments.
- **Operators:** `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, `||`, `!`.
  - `+` works on numbers, strings (`"a" + "b"`), lists (`[1] + [2]`), and **`Mesh + Mesh`** (merges parts).
- **List indexing:** `items[0]`, `items[-1]`.

### Critical Gotchas (Do NOT Hallucinate!)
- NO `def` — use `fn`.
- NO `class` / `struct` / `while` / `match` / `try`. (Note: `import("...")` IS a built-in function for published `template(...)` files!)
- NO method call syntax (`mesh.move(0, 1, 0)` is **invalid**). Use indented `:` blocks, `->`, or `move(mesh, 0, 1, 0)`.
- NO f-strings or string interpolation — use `"pilar_" + str(i + 1)`.
- NO Python colon blocks on `fn`/`if`/`for` — `fn`, `if`, `else`, and `for` **require curly braces `{ ... }`**. Only pipelines use `:` + indentation.
- `color(...)` requires a Mesh as first arg (or inside a pipeline).

## 3. Complete Built-in API Reference

### 3D Primitives (centered at origin `(0, 0, 0)`)
- `cube(size = 1.0)` | `cube(width, height, depth)` | named `size:`, `width:`, `height:`, `depth:`
- `sphere(radius = 1.0, segments = 16, rings = 12)`
- `cylinder(radius = 1.0, height = 2.0, segments = 24, radius_top = null)` (`radius_top: 0` creates a cone; `radius: 0` creates an inverted cone)
- `cone(radius = 1.0, height = 2.0, segments = 24)`
- `pyramid(base = 1.0, height = 1.0, sides = 4)` (`sides = 4` produces an axis-aligned square base of edge `base`)
- `plane(width = 1.0, depth = 1.0, subdivisions = 1)` (XZ plane at `y = 0`, normal `+Y`)

### 3D Transforms & Scene Functions
- `move(mesh, x = 0, y = 0, z = 0)` (alias: `translate`) — pipeable
- `rotate(mesh, x = 0, y = 0, z = 0)` — degrees, order `Rx → Ry → Rz`, pipeable
- `scale(mesh, x = 1, y = null, z = null)` — single arg = uniform; negative scale reverses winding to keep outward normals valid; pipeable
- `name(mesh, label)` — sets object name (`o <label>` in OBJ / prim name in USD/glTF); pipeable
- `color(mesh, "#RRGGBB" | "#RGB" | "named_color" | r, g, b)` — accepts RGB `0..1` or `0..255`, or named args `hex:` / `r:, g:, b:`; named colors: `black`, `white`, `gray`, `grey`, `red`, `green`, `blue`, `yellow`, `orange`, `purple`, `cyan`, `brown`, `pink`; pipeable
- `merge(...items)` — merges Meshes and nested lists of Meshes; pipeable
- `group(label, ...items)` — merges and renames under `label`
- `export(target, filename = "output.obj", format = null)` — exports to 13 native formats, prints summary, returns the `Mesh`; pipeable
- `load(filename)` — loads a `Mesh` from `.obj` (+ `.mtl`), `.stl` (binary or ASCII), `.off`, `.ply`, `.glb`, `.gltf`, or `.3mf`
- `info(mesh)` — prints part/vertex/face counts and bounding box, returns the `Mesh`; pipeable
- **Templates & Publishing:**
  - `template(...items)` or `template("name", ...items)` — registers a reusable 3D template
  - `pub(True)` / `pub(False)` (also accepts `true`/`false` or piped `mesh: pub(True)`) — marks a file's template(s) as importable
  - `import(name, template_name = null)` — loads a published template from `script_dir`, `templates/`, or `.nodelang/templates/` (fails if `pub(True)` is missing or on circular imports)
- **Cloning & Non-Overlapping Areas:**
  - `clone(target, count = 1, area = expand, ...opts)` — clones a `Mesh`/template with guaranteed zero AABB overlap
  - `count(mesh, n)` — sets clone count (order-independent with `area(...)`)
  - `area(mesh, type, ...opts)` — supports 11 area constants: `expand`, `grid`, `line`, `stack`, `wall`, `circle`, `spiral`, `hex`, `scatter`, `terrain`, `cube_grid` (options: `gap:`, `cols:`, `layers:`, `axis:`, `stagger:`, `radius:`, `face_center:`, `seed:`)

### Math, Constants, & Utilities
- **Constants:** `PI`, `pi`, `TAU`
- **Math:** `sin(x)`, `cos(x)`, `tan(x)`, `sqrt(x)`, `abs(x)`, `min(...)`, `max(...)`, `floor(x)`, `ceil(x)`, `round(x, digits = 0)`, `pow(base, exp)`, `rad(deg)`, `deg(rad)`
- **Utilities:** `print(...)`, `str(x)`, `int(x)`, `float(x)`, `len(x)`, `push(list, item)`, `range(start, end, step = 1)`

### Native 3D Formats
- **Export (13 formats + aliases):**
  - `.obj` (writes companion `.mtl` automatically **only when at least one part has a color**)
  - `.glb`, `.gltf` (glTF 2.0 with PBR `baseColorFactor` converted sRGB → linear)
  - `.stl` (binary default; pass `format: "stl_ascii"` for ASCII)
  - `.ply` (ASCII 1.0; adds `uchar red/green/blue` when colored)
  - `.3mf` (ZIP/XML 3D printing)
  - `.dae` / `.collada` (COLLADA 1.4.1 XML)
  - `.usda` / `.usd` (OpenUSD ASCII `#usda 1.0`, includes `primvars:displayColor` when colored)
  - `.off` (Geomview OFF ASCII)
  - `.x3d` (X3D 3.3 Interchange XML, includes `<Material diffuseColor>` when colored)
  - `.dxf` (AutoCAD ASCII DXF `3DFACE`)
  - `.scad` (OpenSCAD `polyhedron`, CW winding, wraps colored parts in `color([...])`)
  - `.xyz` / `.pts` (ASCII point cloud)
- **Import (`load`):** `.obj`, `.stl` (binary & ASCII), `.off`, `.ply`.

## 4. Complete Idiomatic Example
```node
create kulit = "#F5CD30"

fn buat_kepala(warna) {
    create k = cylinder(radius: 0.6, height: 0.8, segments: 24):
        move(0, 4.4, 0)
        color(warna)
        name("kepala")
    return k
}

create badan = cube(2.0, 2.0, 1.0):
    move(0, 3.0, 0)
    color("#0D69AC")
    name("badan")

merge(badan, buat_kepala(kulit)):
    info()
    export("out/avatar.glb")
    export("out/avatar.obj")
```

## 5. CLI Commands & Verification
```sh
node examples/cube.node              # Smart wrapper (routes *.node to nodelang, else Node.js)
nodelang examples/house.node         # Direct CLI (or: python -m nodelang ...)
nodelang roblox_char.node            # Exports out/roblox_noob.glb + .obj/.mtl
nodelang tokens examples/cube.node   # Inspect token stream
nodelang ast examples/cube.node      # Inspect AST
nodelang formats                     # List native export/import formats
nodelang formats --check .glb        # Check a specific extension
nodelang repl                        # Interactive REPL
node server start                    # Launch NodeLang 3D Studio at http://localhost:6969
nodelang server status               # Check running Studio server
nodelang server stop                 # Stop running Studio server
node migrate rust [path] [--out dir] # Compile .node files to Node Rust (.nodest v1)
node src-cli                         # Interactive terminal SRC (arrow keys + Enter)
nodelang setup                       # Interactive port (default 6969) & workspace wizard
npm install -g @nodelang/cli         # Global npm CLI installation
nodelang lsp                         # LSP server over binary stdio (JSON-RPC 2.0)
nodelang install-shell               # Install smart `node *.node` shell hook (bash/zsh/fish/powershell/pwsh)
python -m unittest discover -s tests -v
```

### Editor Extensions
- **VS Code (`editors/vscode/`):** rebuild & install via `python editors/vscode/build_vsix.py --install` (syncs `logo/node-lang.png`, outputs `editors/vscode/dist/nodelang-0.3.1.vsix`).
- **Zed (`editors/zed/`):** compile WASM via `cargo build --manifest-path editors/zed/Cargo.toml --target wasm32-wasip2 --release`, then `zed: install dev extension` → select `editors/zed`.

## 6. Repository Map & Maintainer Invariants
- `nodelang/`: `errors.py`, `tokens.py`, `lexer.py`, `ast_nodes.py`, `parser.py`, `geometry.py`, `exporters.py`, `importers.py`, `interpreter.py`, `lsp_server.py`, `shell_setup.py`, `repl.py`, `__main__.py`.
- `examples/`: `cube.node`, `house.node`, `temple.node`. Also `roblox_char.node` at repo root.
- `editors/vscode/` & `editors/zed/` + `.vscode/` workspace configs.
- `tests/`: `test_lexer.py`, `test_parser.py`, `test_geometry.py`, `test_interpreter.py`, `test_formats.py`, `test_shell_setup.py`, `test_vscode_extension.py`, `test_lsp.py`.
- **Legacy prototypes (do NOT modify or break):** `node.py`, `cube.py`, `cube.obj`.

### Rules When Modifying This Repo
1. **Zero external dependencies** in `nodelang/` (pure Python 3.10+ stdlib only) and keep modules structured cleanly for a future Rust `v1` port.
2. **Always keep built-ins synchronized** across:
   - `nodelang/interpreter.py`
   - `nodelang/lsp_server.py` (`_BUILTINS`)
   - `editors/vscode/languageData.js` (`BUILTINS`)
   - `editors/vscode/syntaxes/nodelang.tmLanguage.json` & `editors/zed/languages/nodelang/highlights.scm`
   *(Synchronization is automatically enforced by `tests/test_vscode_extension.py` and `tests/test_lsp.py`.)*
3. **Preserve LF line endings** in `.sh`, `.py`, `.node`, `.md`, `.toml`, and exported text `.obj`/`.ply`/etc. files (`.cmd` uses CRLF).
4. **Always run** `python -m unittest discover -s tests -v` after changes.
