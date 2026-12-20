<p align="center">
  <img src="../logo/node-banner.png" width="560" alt="NodeLang Banner">
</p>

# NodeLang (v0.1)

[English](../README.md) | [Bahasa Indonesia](README.id.md) | [Bahasa Melayu](README.ms.md) | [Tiếng Việt](README.vi.md) | [简体中文](README.zh.md) | **Filipino** | [日本語](README.ja.md) | [한국어](README.ko.md) | [Español](README.es.md) | [Português](README.pt.md)

Ang **NodeLang** ay isang procedural 3D modeling programming language (`.node`) na sumusuporta sa **13 native 3D export format** (`.obj`+`.mtl`, `.glb`, `.gltf`, `.stl` binary/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`) at **7 native import format** (`.obj`, `.stl`, `.off`, `.ply`, `.glb`, `.gltf`, `.3mf`). May kasama itong magagamit muling **3D Templates** (`template`/`pub`/`import`), **walang-patong na cloning** (`clone`/`count`/`area` na may 11 layout types), at **NodeLang 3D Studio** (`http://localhost:6969`). Ang bersyong `v0.1` ay ginawa sa purong Python `3.10+` nang walang external dependencies at nakaayos sa arkitekturang **Lexer → Parser → AST → Interpreter → Geometry Kernel → Exporters / Importers** para sa malinis na 1:1 port sa Rust sa `v1`.

> Ang mga lumang prototype file (`node.py`, `cube.py`, `cube.obj`) ay nananatiling hindi ginagalaw.

## Pag-install (Windows, macOS, Linux)

Siguraduhing naka-install na ang **Python 3.10+**.

### Windows (PowerShell)
```powershell
.\install.ps1
# pagkatapos ay i-reload ang profile (o magbukas ng bagong terminal):
. $PROFILE
```

### macOS & Linux (`zsh` / `bash` / `fish`)
```sh
chmod +x install.sh
./install.sh
# pagkatapos ay i-reload ang shell profile (ayon sa output ng installer), hal.:
source ~/.zshrc   # macOS (default zsh)
source ~/.bashrc  # Linux (default bash)
```

### Manual (lahat ng OS)
```sh
python3 -m pip install -e .        # Windows: python -m pip install -e .
nodelang install-shell             # auto-detect ng shell at pag-install ng smart wrapper
# o pumili ng partikular na shell:
nodelang install-shell --shell zsh # opsyon: bash, zsh, fish, powershell, pwsh
nodelang shell-hook bash           # i-print lamang ang snippet nang hindi nagsusulat ng file
nodelang uninstall-shell           # ligtas na alisin ang wrapper
```

## Paano Patakbuhin

```sh
# Patakbuhin nang direkta ang .node file gamit ang smart `node` wrapper
node examples/cube.node
node examples/house.node
node examples/temple.node
node examples/dirt_field.node

# Buksan ang NodeLang 3D Studio (realtime preview at code editor)
node server start

# Suriin ang tokens at AST
node tokens examples/cube.node
node ast examples/cube.node

# Tingnan ang mga sinusuportahang 3D format
nodelang formats
nodelang formats --check .glb

# Interactive mode (REPL)
nodelang repl
# o simpleng:
nodelang

# Eksplisitong alternatibo nang walang wrapper
python -m nodelang examples/cube.node   # Linux/macOS: python3 -m nodelang ...

# Patakbuhin ang lahat ng unit at integration tests
python -m unittest discover -s tests -v # Linux/macOS: python3 -m unittest ...
```

> **Paalala tungkol sa Node.js:** Ang smart wrapper (`bash`, `zsh`, `fish`, PowerShell, `pwsh`, at `node.cmd` para sa CMD sa folder ng proyekto) ay nagpapasa lamang ng mga `.node` command (kasama ang `node run/tokens/ast <file>.node`) at `node server start/stop/status` papunta sa `nodelang`. Ang iba pang command tulad ng `node -v`, `node app.js`, o `npm` ay patuloy na pinatatakbo nang direkta ng iyong Node.js (`nvm`, `fnm`, `volta`, Homebrew, o system Node).

## Mga Editor Extension (VS Code & Zed)

### VS Code / Antigravity / Cursor (`editors/vscode/` & `.vscode/`)
Pinakabagong handang i-install na package: **`editors/vscode/dist/nodelang-0.4.0.vsix`**

```powershell
# I-build at i-install nang direkta sa VS Code
python editors/vscode/build_vsix.py --install
```

O i-install nang manual sa VS Code: **Extensions** → **`...`** → **Install from VSIX...** → piliin ang `editors/vscode/dist/nodelang-0.4.0.vsix`.
*(Opsyonal: i-enable ang **"NodeLang Icons"** file icon theme kung natatabunan ng kasalukuyang icon theme ang `.node` logo.)*

Kasama rin sa workspace na ito ang folder na **`.vscode/`** (`settings.json`, `tasks.json`, `extensions.json`, `manifest.json`) para awtomatikong makilala ang `*.node` bilang `nodelang`, gumana ang semantic highlighting at autocomplete sa loob ng `export("...")` strings, at mapatakbo agad ang bukas na `.node` file gamit ang `Ctrl+Shift+B`.

### Zed (`editors/zed/`)
Ang **`extension.toml`** manifest lamang ang binabasa ng Zed (hindi ang `.vscode/manifest.json` / `package.json`). May kumpletong Zed extension sa **`editors/zed/`** (vector SVG `NodeLang Icons`, syntax highlighting, at `nodelang lsp`):

1. Buksan ang **Zed** → pindutin ang `Ctrl+Shift+P` (macOS: `Cmd+Shift+P`) → piliin ang **`zed: install dev extension`**.
2. Piliin ang folder na **`editors/zed`** (hindi `.vscode`).
3. *(Opsyonal)* Idagdag ang `"semantic_tokens": "combined"` sa `settings.json` ng Zed para sa buong LSP semantic coloring, at piliin ang **`NodeLang Icons (Dark)`** / **`NodeLang Icons (Light)`**.

## Maikling Halimbawa

```node
// Istilong pipeline na naka-indent tulad ng Python (tab / spaces pagkatapos ng ':')
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")

cube(4):
    move(4, 4, 4)
    name("kubus")
    export("out/cube.obj")
```

## Pangunahing Sintaks

- **Mga variable / bagay**: `create x = 10` (o alias `let x = 10`), muling pagtalaga `x = x + 5`
- **Mga uri ng datos**: integer, float, string (`"..."`), boolean (`true`/`false`), `null`, list (`[1, 2, 3]`), at `Mesh`
- **Mga komento**: `// linya`, `# linya`, `/* bloke */`
- **Naka-indent na pipeline** (inirerekomenda): tapusin ang linya gamit ang `:` at mag-indent (tab/space) sa mga susunod na linya (`a:\n    f(b)\n    g(c)` ay katumbas ng `g(f(a, b), c)`)
- **Isang-linyang pipeline** (opsyonal / compatibility): `a -> f(b)` o `a |> f(b)`
- **Mga may-pangalang argumento**: `cylinder(radius: 0.5, height: 3)` o `cylinder(radius = 0.5, height = 3)`
- **Mga operator**: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, `||`, `!` (pinagsasama rin ng `+` ang dalawang `Mesh` o dalawang list)
- **Kondisyon at loop**: `if / else if / else`, `for i in 0..6 { ... }`, `for i in 0..=6 { ... }`
- **Mga function**: `fn name(a, b = 1.0) { return ... }`

## Mga Karaniwang Built-in

### Mga 3D Primitive
| Function | Paglalarawan |
| --- | --- |
| `cube(size)` / `cube(w, h, d)` / `cube(width:, height:, depth:)` | Kahon/cube na nakasentro sa `(0, 0, 0)` |
| `sphere(radius=1, segments=16, rings=12)` | UV sphere |
| `cylinder(radius=1, height=2, segments=24, radius_top=null)` | Cylinder o frustum |
| `cone(radius=1, height=2, segments=24)` | Cone |
| `pyramid(base=1, height=1, sides=4)` | Pyramid (`sides=4` ay may parisukat na base na nakahanay sa axis) |
| `plane(width=1, depth=1, subdivisions=1)` | XZ plane sa `y = 0` na nakaharap sa `+Y` |

### Mga Transform at Scene
- `move(mesh, x=0, y=0, z=0)` (alias `translate`)
- `rotate(mesh, x=0, y=0, z=0)` (sa degrees, pagkakasunod `Rx → Ry → Rz`)
- `scale(mesh, x=1, y=null, z=null)` (iisang arg = uniform; awtomatikong binabaliktad ng negatibong scale ang winding para manatiling palabas ang normals)
- `name(mesh, label)` — nagtatakda ng pangalan ng bagay (`o <label>` sa `.obj`, pangalan ng prim sa USD/glTF)
- `color(mesh, "#RRGGBB" | "yellow" | r, g, b)` — naglalagay ng kulay/material (sumusuporta sa RGB `0..1` o `0..255`; awtomatikong naisasama sa `.glb`/`.gltf`, `.obj`+`.mtl`, `.ply`, `.usda`, `.x3d`, `.scad`)
- `merge(...)` — pinagsasama ang maraming `Mesh` o list ng `Mesh`
- `group(label, ...)` — pinagsasama at pinapangalanan
- `export(mesh, filename="output.obj", format=null)` — awtomatikong nag-e-export sa **13 native 3D format** (`.obj`, `.glb`, `.gltf`, `.stl` binary/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`)
- `load(filename)` — naglo-load ng mesh mula sa **7 native 3D format**: **`.obj`**, **`.stl`** (binary/ASCII), **`.off`**, **`.ply`**, **`.glb`**, **`.gltf`**, o **`.3mf`**
- `info(mesh)` — nagpapakita ng buod ng bilang ng bagay, vertex, face, at bounding box

Suriin ang mga format gamit ang CLI:
```sh
nodelang formats
nodelang formats --check .glb
```

Halimbawa ng multi-format export at import:
```node
create meja = load("models/meja.obj"):
    move(0, 0.5, 0)
    export("out/meja.glb")
    export("out/meja.stl", format: "stl_ascii")
    export("out/meja.3mf")
```

### Mga 3D Template (`template`, `pub`, `import`)
```node
// examples/templates/dirt_block.node
pub(True)

create tanah = cube(1.0, 0.78, 1.0):
    move(0, 0.39, 0)
    color("#8B5A2B")
    name("dirt")

create rumput = cube(1.0, 0.22, 1.0):
    move(0, 0.89, 0)
    color("#55AA44")
    name("grass")

template(tanah, rumput)
```
```node
// examples/dirt_field.node
create blok = import("dirt_block")

clone(blok):
    count(25)
    area(expand)
    export("out/dirt_field.glb")
```

### Cloning at 11 Uri ng Walang-Patong na Area
Gamitin ang `clone(obj)` kasama ang `count(n)` at `area(type, ...)`:
- `expand` (kumakalat na parang dirt block nang walang banggaan), `grid`, `line`, `stack`, `wall`, `circle`, `spiral`, `hex`, `scatter`, `terrain`, `cube_grid`.

### NodeLang 3D Studio (`http://localhost:6969`)
```sh
node server start     # buksan ang workspace, 3D files, code editor at realtime preview
node server status
node server stop
```

### Matematika at Mga Utility
- Mga constant: `PI`, `pi`, `TAU`
- Mga math function: `sin`, `cos`, `tan`, `sqrt`, `abs`, `min`, `max`, `floor`, `ceil`, `round`, `pow`, `rad`, `deg`
- Mga utility: `print`, `str`, `int`, `float`, `len`, `push`, `range`

## Plano sa Pag-port sa Rust (`v1`)

| Module sa Python (`v0.1`) | Katumbas sa Rust (`v1`) |
| --- | --- |
| `nodelang/errors.py` | `src/error.rs` (`Span`, `NodeLangError`) |
| `nodelang/tokens.py` | `src/token.rs` (`enum TokenKind`, `struct Token`) |
| `nodelang/lexer.py` | `src/lexer.rs` |
| `nodelang/ast_nodes.py` | `src/ast.rs` (`enum Stmt`, `enum Expr`) |
| `nodelang/parser.py` | `src/parser.rs` |
| `nodelang/geometry.py` | `src/geometry.rs` (`struct Mesh`, `struct MeshPart`) |
| `nodelang/exporters.py` | `src/export.rs` (13 native 3D formats) |
| `nodelang/importers.py` | `src/import.rs` (7 native 3D formats) |
| `nodelang/cloner.py` | `src/cloner.rs` (11 walang-patong na area) |
| `nodelang/interpreter.py` | `src/eval.rs` & `src/builtins.rs` |
| `nodelang/lsp_server.py` | `src/lsp.rs` (LSP JSON-RPC 2.0) |
| `nodelang/server.py` | `src/server.rs` (NodeLang 3D Studio HTTP server) |
| `nodelang/repl.py` & `__main__.py` | `src/main.rs` (`clap` / `rustyline`) |
