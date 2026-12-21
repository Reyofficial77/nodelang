<p align="center">
  <img src="logo/node-banner.png" width="560" alt="NodeLang Banner">
</p>

# NodeLang (v0.1)

**English** | [Bahasa Indonesia](docs/README.id.md) | [Bahasa Melayu](docs/README.ms.md) | [Tiếng Việt](docs/README.vi.md) | [简体中文](docs/README.zh.md) | [Filipino](docs/README.fil.md) | [日本語](docs/README.ja.md) | [한국어](docs/README.ko.md) | [Español](docs/README.es.md) | [Português](docs/README.pt.md)

**Documentation:** **[CODE.md](CODE.md)** (Syntax & Built-ins Reference) · **[COMMAND.md](COMMAND.md)** (CLI Command Reference)

**NodeLang** is a procedural 3D modeling programming language (`.node`) that supports **13 native 3D export formats** (`.obj`+`.mtl`, `.glb`, `.gltf`, `.stl` binary/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`) and **7 native import formats** (`.obj`, `.stl`, `.off`, `.ply`, `.glb`, `.gltf`, `.3mf`). It includes reusable **3D Templates** (`template`/`pub`/`import`), **zero-overlap cloning** (`clone`/`count`/`area` with 11 layout types), and **NodeLang 3D Studio** (`http://localhost:6969`). Version `v0.1` is written in pure Python `3.10+` with zero external dependencies and is structured along **Lexer → Parser → AST → Interpreter → Geometry Kernel → Exporters / Importers** for a clean 1:1 port to Rust in `v1`.

> Legacy prototype files (`node.py`, `cube.py`, `cube.obj`) remain untouched.

## Installation (Windows, macOS, Linux)

Make sure **Python 3.10+** is installed.

### Global npm Install (Recommended, all OSes)
```sh
npm install -g @nodelang/cli --foreground-scripts
```
During installation, you can interactively configure defaults (**press Enter to keep defaults**):
- **Studio Port** (default: `6969`)
- **Bind Host** (default: `127.0.0.1`)
- **Auto-open browser** on `node server start` (default: `Y`)
- **Default export format** (default: `glb`)
- **Default workspace directory** (default: active folder)
- **Install smart `node` shell wrapper** (default: `Y`)

Configuration is saved to `~/.nodelang/config.json` and synced to `~/.nodelang/servers.json`. To install silently or reconfigure later:
```sh
npm install -g @nodelang/cli   # silent install using defaults (port 6969)
nodelang setup                 # reconfigure interactively anytime
```

### Windows (PowerShell, from repo)
```powershell
.\install.ps1
# then reload your profile (or open a new terminal):
. $PROFILE
```

### macOS & Linux (`zsh` / `bash` / `fish`, from repo)
```sh
chmod +x install.sh
./install.sh
# then reload your shell profile (per installer output), e.g.:
source ~/.zshrc   # macOS (default zsh)
source ~/.bashrc  # Linux (default bash)
```

### Termux (Android)
```sh
pkg update && pkg install -y nodejs python
npm install -g @nodelang/cli --registry=https://registry.npmjs.org/ --foreground-scripts
source ~/.bashrc
node server start --no-open   # open http://127.0.0.1:6969 in your mobile browser
node src-cli                  # compact terminal SRC for portrait screens
```

### Manual (all OSes)
```sh
python3 -m pip install -e .        # Windows: python -m pip install -e .
nodelang install-shell             # auto-detect shell & install smart wrapper
# or pick a specific shell:
nodelang install-shell --shell zsh # options: bash, zsh, fish, powershell, pwsh
nodelang shell-hook bash           # print snippet only without writing files
nodelang uninstall-shell           # safely remove the wrapper
```

## Usage

```sh
# Run .node files directly using the smart `node` wrapper
node examples/cube.node
node examples/house.node
node examples/temple.node
node examples/dirt_field.node

# Launch NodeLang 3D Studio (realtime preview & code editor)
node server start

# Launch Server Resource Control (GUI & interactive arrow-key CLI)
node src
node src-cli

# Migrate .node files to Node Rust (.nodest)
node migrate rust
node migrate rust examples --out migrated

# Inspect tokens and AST
node tokens examples/cube.node
node ast examples/cube.node

# List supported 3D formats
nodelang formats
nodelang formats --check .glb

# Interactive mode (REPL)
nodelang repl
# or simply:
nodelang

# Explicit alternative without the wrapper
python -m nodelang examples/cube.node   # Linux/macOS: python3 -m nodelang ...

# Run all unit & integration tests
python -m unittest discover -s tests -v # Linux/macOS: python3 -m unittest ...
```

> **Node.js Note:** The smart wrapper (`bash`, `zsh`, `fish`, PowerShell, `pwsh`, and `node.cmd` for CMD inside the project folder) forwards `*.node`, `node run/tokens/ast <file>.node`, `node server start/stop/restart/status`, `node src`, `node src-cli`, `node setup`, and `node migrate rust` to `nodelang`, as well as `*.ns`, `node run <file>.ns`, and `node import <file>.ns` to `node-rust`. All other commands such as `node -v`, `node app.js`, or `npm` continue to run directly via your Node.js executable (`nvm`, `fnm`, `volta`, Homebrew, or system Node).

## Editor Extensions (VS Code & Zed)

### VS Code / Antigravity / Cursor (`editors/vscode/` & `.vscode/`)
Latest ready-to-install package: **`editors/vscode/dist/nodelang-1.0.0.vsix`**

```powershell
# Build & install directly into VS Code
python editors/vscode/build_vsix.py --install
```

Or install manually in VS Code: **Extensions** → **`...`** → **Install from VSIX...** → select `editors/vscode/dist/nodelang-1.0.0.vsix`.
*(Optional: enable the **"NodeLang Icons"** file icon theme if your active icon theme overrides the `.node` logo.)*

This workspace also includes **`.vscode/`** (`settings.json`, `tasks.json`, `extensions.json`, `manifest.json`), so `*.node` files are automatically recognized as `nodelang`, semantic highlighting and autocomplete inside `export("...")` strings are active, and pressing `Ctrl+Shift+B` runs the open `.node` file immediately.

### Zed (`editors/zed/`)
Zed reads **`extension.toml`** manifests (not `.vscode/manifest.json` / `package.json`). A full Zed extension is included in **`editors/zed/`** (vector SVG `NodeLang Icons`, syntax highlighting, and `nodelang lsp`):

1. Open **Zed** → press `Ctrl+Shift+P` (macOS: `Cmd+Shift+P`) → select **`zed: install dev extension`**.
2. Choose the **`editors/zed`** folder (not `.vscode`).
3. *(Optional)* Add `"semantic_tokens": "combined"` to your Zed `settings.json` for full LSP semantic coloring, and select **`NodeLang Icons (Dark)`** / **`NodeLang Icons (Light)`**.

## Quick Example

```node
// Pythonic indented pipeline style (tab / spaces after ':')
create ground = plane(16, 16, subdivisions: 4):
    name("ground")

cube(4):
    move(4, 4, 4)
    name("box_mesh")
    export("out/cube.obj")

println("Hello world")
```

## Core Syntax

- **Variables / objects**: `create x = 10` (or alias `let x = 10`), reassignment `x = x + 5`
- **Data types**: integer, float, string (`"..."`), boolean (`true`/`false`), `null`, list (`[1, 2, 3]`), and `Mesh`
- **Comments**: `// line`, `# line`, `/* block */`
- **Indented pipelines** (recommended): end a line with `:` and indent (tabs/spaces) subsequent steps (`a:\n    f(b)\n    g(c)` equals `g(f(a, b), c)`)
- **Inline pipelines** (optional / compatibility): `a -> f(b)` or `a |> f(b)`
- **Named arguments**: `cylinder(radius: 0.5, height: 3)` or `cylinder(radius = 0.5, height = 3)`
- **Operators**: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, `||`, `!` (`+` also merges two `Mesh` values or two lists)
- **Control flow & loops**: `if / else if / else`, `for i in 0..6 { ... }`, `for i in 0..=6 { ... }`
- **Functions**: `fn name(a, b = 1.0) { return ... }`

## Standard Built-ins

### 3D Primitives
| Function | Description |
| --- | --- |
| `cube(size)` / `cube(w, h, d)` / `cube(width:, height:, depth:)` | Box/cube centered at `(0, 0, 0)` |
| `sphere(radius=1, segments=16, rings=12)` | UV sphere |
| `cylinder(radius=1, height=2, segments=24, radius_top=null)` | Cylinder or frustum |
| `cone(radius=1, height=2, segments=24)` | Cone |
| `pyramid(base=1, height=1, sides=4)` | Pyramid (`sides=4` produces an axis-aligned square base) |
| `plane(width=1, depth=1, subdivisions=1)` | XZ plane at `y = 0` facing `+Y` |

### Transforms & Scene
- `move(mesh, x=0, y=0, z=0)` (alias `translate`)
- `rotate(mesh, x=0, y=0, z=0)` (degrees, order `Rx → Ry → Rz`)
- `scale(mesh, x=1, y=null, z=null)` (single arg = uniform; negative scale reverses winding to preserve outward normals)
- `name(mesh, label)` — sets object name (`o <label>` in `.obj`, prim name in USD/glTF)
- `color(mesh, "#RRGGBB" | "yellow" | r, g, b)` — applies color/material (supports RGB `0..1` or `0..255`; exported automatically to `.glb`/`.gltf`, `.obj`+`.mtl`, `.ply`, `.usda`, `.x3d`, `.scad`)
- `merge(...)` — merges multiple `Mesh` objects or lists of `Mesh`
- `group(label, ...)` — merges and assigns a name
- `export(mesh, filename="output.obj", format=null)` — exports to **13 native 3D formats** (`.obj`, `.glb`, `.gltf`, `.stl` binary/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`)
- `load(filename)` — imports a mesh from **7 native 3D formats**: **`.obj`**, **`.stl`** (binary/ASCII), **`.off`**, **`.ply`**, **`.glb`**, **`.gltf`**, or **`.3mf`**
- `info(mesh)` — prints part, vertex, face counts, and bounding box

Check formats via CLI:
```sh
nodelang formats
nodelang formats --check .glb
```

Multi-format export & import example:
```node
create table = load("models/table.obj"):
    move(0, 0.5, 0)
    export("out/table.glb")
    export("out/table.stl", format: "stl_ascii")
    export("out/table.3mf")
```

### 3D Templates (`template`, `pub`, `import`)
```node
// templates/dirt_block.node
pub(True)

create dirt = cube(1.0, 0.78, 1.0):
    move(0, 0.39, 0)
    color("#8B5A2B")
    name("dirt")

create grass = cube(1.0, 0.22, 1.0):
    move(0, 0.89, 0)
    color("#55AA44")
    name("grass")

template(dirt, grass)
```
```node
// dirt_field.node
create block = import("dirt_block")

clone(block):
    count(25)
    area(expand)
    export("out/dirt_field.glb")
```

### Cloning & 11 Non-Overlapping Area Types
Use `clone(obj)` together with `count(n)` and `area(type, ...)`:
- `expand` (spreads outward like dirt blocks with zero overlap), `grid`, `line`, `stack`, `wall`, `circle`, `spiral`, `hex`, `scatter`, `terrain`, `cube_grid`.

### NodeLang 3D Studio (`http://localhost:6969`)
```sh
node server start     # browse workspace, view 3D files, edit code with realtime preview
node server status
node server stop
```

### Math & Utilities
- Constants: `PI`, `pi`, `TAU`
- Math functions: `sin`, `cos`, `tan`, `sqrt`, `abs`, `min`, `max`, `floor`, `ceil`, `round`, `pow`, `rad`, `deg`
- Utilities: `print`, `println`, `str`, `int`, `float`, `len`, `push`, `range` (e.g. `println("Hello world")`)

## Rust Porting Plan (`v1`)

| Python Module (`v0.1`) | Rust Equivalent (`v1`) |
| --- | --- |
| `nodelang/errors.py` | `src/error.rs` (`Span`, `NodeLangError`) |
| `nodelang/tokens.py` | `src/token.rs` (`enum TokenKind`, `struct Token`) |
| `nodelang/lexer.py` | `src/lexer.rs` |
| `nodelang/ast_nodes.py` | `src/ast.rs` (`enum Stmt`, `enum Expr`) |
| `nodelang/parser.py` | `src/parser.rs` |
| `nodelang/geometry.py` | `src/geometry.rs` (`struct Mesh`, `struct MeshPart`) |
| `nodelang/exporters.py` | `src/export.rs` (13 native 3D formats) |
| `nodelang/importers.py` | `src/import.rs` (7 native 3D formats) |
| `nodelang/cloner.py` | `src/cloner.rs` (11 zero-overlap area layouts) |
| `nodelang/interpreter.py` | `src/eval.rs` & `src/builtins.rs` |
| `nodelang/lsp_server.py` | `src/lsp.rs` (JSON-RPC 2.0 LSP) |
| `nodelang/server.py` | `src/server.rs` (NodeLang 3D Studio HTTP server) |
| `nodelang/repl.py` & `__main__.py` | `src/main.rs` (`clap` / `rustyline`) |
