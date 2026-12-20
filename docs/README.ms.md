<p align="center">
  <img src="../logo/node-banner.png" width="560" alt="NodeLang Banner">
</p>

# NodeLang (v0.1)

[English](../README.md) | [Bahasa Indonesia](README.id.md) | **Bahasa Melayu** | [Tiếng Việt](README.vi.md) | [简体中文](README.zh.md) | [Filipino](README.fil.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Español](README.es.md) | [Português](README.pt.md)

**NodeLang** ialah bahasa pengaturcaraan pemodelan 3D secara prosedur (`.node`) yang menyokong **13 format eksport 3D asli** (`.obj`+`.mtl`, `.glb`, `.gltf`, `.stl` binari/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`) dan **7 format import asli** (`.obj`, `.stl`, `.off`, `.ply`, `.glb`, `.gltf`, `.3mf`). Ia dilengkapi **Templat 3D** (`template`/`pub`/`import`), **pengklonan tanpa pertindihan** (`clone`/`count`/`area` dengan 11 jenis susun atur), serta **NodeLang 3D Studio** (`http://localhost:6969`). Versi `v0.1` dibina dengan Python `3.10+` tulen tanpa kebergantungan luaran dan disusun dengan seni bina **Lexer → Parser → AST → Interpreter → Geometry Kernel → Exporters / Importers** untuk memudahkan pemindahan 1:1 ke Rust pada `v1`.

> Fail prototaip lama (`node.py`, `cube.py`, `cube.obj`) dikekalkan tanpa perubahan.

## Pemasangan (Windows, macOS, Linux)

Pastikan **Python 3.10+** telah dipasang.

### Windows (PowerShell)
```powershell
.\install.ps1
# kemudian muat semula profil (atau buka terminal baharu):
. $PROFILE
```

### macOS & Linux (`zsh` / `bash` / `fish`)
```sh
chmod +x install.sh
./install.sh
# kemudian muat semula profil shell (mengikut output pemasang), contohnya:
source ~/.zshrc   # macOS (zsh lalai)
source ~/.bashrc  # Linux (bash lalai)
```

### Manual (semua OS)
```sh
python3 -m pip install -e .        # Windows: python -m pip install -e .
nodelang install-shell             # kesan shell secara automatik & pasang smart wrapper
# atau pilih shell tertentu:
nodelang install-shell --shell zsh # pilihan: bash, zsh, fish, powershell, pwsh
nodelang shell-hook bash           # cetak kod sahaja tanpa menulis fail
nodelang uninstall-shell           # buang wrapper dengan selamat
```

## Cara Menjalankan

```sh
# Jalankan fail .node secara terus dengan smart wrapper `node`
node examples/cube.node
node examples/house.node
node examples/temple.node
node examples/dirt_field.node

# Lancarkan NodeLang 3D Studio (pratonton masa nyata & penyunting kod)
node server start

# Periksa token dan AST
node tokens examples/cube.node
node ast examples/cube.node

# Senaraikan format 3D yang disokong
nodelang formats
nodelang formats --check .glb

# Mod interaktif (REPL)
nodelang repl
# atau sekadar:
nodelang

# Alternatif jelas tanpa wrapper
python -m nodelang examples/cube.node   # Linux/macOS: python3 -m nodelang ...

# Jalankan semua ujian unit & integrasi
python -m unittest discover -s tests -v # Linux/macOS: python3 -m unittest ...
```

> **Nota Node.js:** Smart wrapper (`bash`, `zsh`, `fish`, PowerShell, `pwsh`, dan `node.cmd` untuk CMD dalam folder projek) hanya menghantar argumen `.node` (termasuk `node run/tokens/ast <file>.node`) dan `node server start/stop/status` kepada `nodelang`. Arahan lain seperti `node -v`, `node app.js`, atau `npm` kekal dijalankan terus oleh executable Node.js (`nvm`, `fnm`, `volta`, Homebrew, atau Node sistem).

## Sambungan Penyunting (VS Code & Zed)

### VS Code / Antigravity / Cursor (`editors/vscode/` & `.vscode/`)
Fail pakej sedia pasang terkini: **`editors/vscode/dist/nodelang-0.4.0.vsix`**

```powershell
# Bina & pasang terus ke VS Code
python editors/vscode/build_vsix.py --install
```

Atau pasang secara manual dalam VS Code: **Extensions** → **`...`** → **Install from VSIX...** → pilih `editors/vscode/dist/nodelang-0.4.0.vsix`.
*(Pilihan: aktifkan tema ikon fail **"NodeLang Icons"** jika tema ikon aktif menggantikan logo `.node`.)*

Ruang kerja ini turut menyertakan folder **`.vscode/`** (`settings.json`, `tasks.json`, `extensions.json`, `manifest.json`) supaya fail `*.node` dikenali secara automatik sebagai `nodelang`, penyerlahan semantik & autolengkap di dalam rentetan `export("...")` aktif, dan menekan `Ctrl+Shift+B` terus menjalankan fail `.node` yang sedang dibuka.

### Zed (`editors/zed/`)
Zed hanya membaca manifes **`extension.toml`** (bukan `.vscode/manifest.json` / `package.json`). Sambungan Zed lengkap tersedia di **`editors/zed/`** (ikon SVG vektor `NodeLang Icons`, penyerlahan sintaks, dan LSP `nodelang lsp`):

1. Buka **Zed** → tekan `Ctrl+Shift+P` (macOS: `Cmd+Shift+P`) → pilih **`zed: install dev extension`**.
2. Pilih folder **`editors/zed`** (bukan `.vscode`).
3. *(Pilihan)* Tambahkan `"semantic_tokens": "combined"` dalam `settings.json` Zed untuk pewarnaan semantik LSP penuh, kemudian pilih tema ikon **`NodeLang Icons (Dark)`** / **`NodeLang Icons (Light)`**.

## Contoh Ringkas

```node
// Gaya utama mirip Python (inden / tab selepas ':')
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")

cube(4):
    move(4, 4, 4)
    name("kubus")
    export("out/cube.obj")
```

## Sintaks Utama

- **Pemboleh ubah / objek**: `create x = 10` (atau alias `let x = 10`), penugasan semula `x = x + 5`
- **Jenis data**: integer, float, rentetan (`"..."`), boolean (`true`/`false`), `null`, senarai (`[1, 2, 3]`), dan `Mesh`
- **Komen**: `// baris`, `# baris`, `/* blok */`
- **Pipeline berinden** (disyorkan): tamatkan baris dengan `:` lalu gunakan inden (tab/ruang) pada baris seterusnya (`a:\n    f(b)\n    g(c)` bersamaan dengan `g(f(a, b), c)`)
- **Pipeline 1-baris** (pilihan / keserasian): `a -> f(b)` atau `a |> f(b)`
- **Argumen bernama**: `cylinder(radius: 0.5, height: 3)` atau `cylinder(radius = 0.5, height = 3)`
- **Operator**: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, `||`, `!` (operator `+` juga menggabungkan dua `Mesh` atau dua senarai)
- **Percabangan & gelung**: `if / else if / else`, `for i in 0..6 { ... }`, `for i in 0..=6 { ... }`
- **Fungsi**: `fn nama(a, b = 1.0) { return ... }`

## Fungsi Terbina Dalam Piawai

### Primitif 3D
| Fungsi | Penerangan |
| --- | --- |
| `cube(size)` / `cube(w, h, d)` / `cube(width:, height:, depth:)` | Kuboid/kubus berpusat di `(0, 0, 0)` |
| `sphere(radius=1, segments=16, rings=12)` | Sfera UV |
| `cylinder(radius=1, height=2, segments=24, radius_top=null)` | Silinder atau frustum |
| `cone(radius=1, height=2, segments=24)` | Kon |
| `pyramid(base=1, height=1, sides=4)` | Piramid (`sides=4` bertapak segi empat tepat selari paksi) |
| `plane(width=1, depth=1, subdivisions=1)` | Satah XZ pada `y = 0` menghadap `+Y` |

### Transformasi & Adegan
- `move(mesh, x=0, y=0, z=0)` (alias `translate`)
- `rotate(mesh, x=0, y=0, z=0)` (dalam darjah, urutan `Rx → Ry → Rz`)
- `scale(mesh, x=1, y=null, z=null)` (skala tunggal = seragam; skala negatif menyongsangkan winding secara automatik agar normal kekal ke luar)
- `name(mesh, label)` — menetapkan nama objek (`o <label>` dalam `.obj`, nama prim dalam USD/glTF)
- `color(mesh, "#RRGGBB" | "yellow" | r, g, b)` — memberi warna/bahan pada objek (menyokong RGB `0..1` atau `0..255`; disimpan secara automatik ke `.glb`/`.gltf`, `.obj`+`.mtl`, `.ply`, `.usda`, `.x3d`, `.scad`)
- `merge(...)` — menggabungkan beberapa `Mesh` atau senarai `Mesh`
- `group(label, ...)` — menggabungkan dan menamakan semula
- `export(mesh, filename="output.obj", format=null)` — eksport automatik ke **13 format 3D asli** (`.obj`, `.glb`, `.gltf`, `.stl` binari/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`)
- `load(filename)` — memuatkan mesh daripada **7 format 3D asli**: **`.obj`**, **`.stl`** (binari/ASCII), **`.off`**, **`.ply`**, **`.glb`**, **`.gltf`**, atau **`.3mf`**
- `info(mesh)` — memaparkan ringkasan bilangan objek, bucu, muka, dan sempadan

Semak senarai format melalui CLI:
```sh
nodelang formats
nodelang formats --check .glb
```

Contoh eksport pelbagai format & import:
```node
create meja = load("models/meja.obj"):
    move(0, 0.5, 0)
    export("out/meja.glb")
    export("out/meja.stl", format: "stl_ascii")
    export("out/meja.3mf")
```

### Templat 3D (`template`, `pub`, `import`)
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

### Pengklonan & 11 Jenis Kawasan Tanpa Pertindihan
Gunakan `clone(obj)` bersama `count(n)` dan `area(jenis, ...)`:
- `expand` (merebak seperti blok tanah tanpa bertindih), `grid`, `line`, `stack`, `wall`, `circle`, `spiral`, `hex`, `scatter`, `terrain`, `cube_grid`.

### NodeLang 3D Studio (`http://localhost:6969`)
```sh
node server start     # buka ruang kerja, fail 3D, penyunting kod & pratonton masa nyata
node server status
node server stop
```

### Matematik & Utiliti
- Pemalar: `PI`, `pi`, `TAU`
- Fungsi matematik: `sin`, `cos`, `tan`, `sqrt`, `abs`, `min`, `max`, `floor`, `ceil`, `round`, `pow`, `rad`, `deg`
- Utiliti: `print`, `str`, `int`, `float`, `len`, `push`, `range`

## Pelan Pemindahan ke Rust (`v1`)

| Modul Python (`v0.1`) | Padanan Rust (`v1`) |
| --- | --- |
| `nodelang/errors.py` | `src/error.rs` (`Span`, `NodeLangError`) |
| `nodelang/tokens.py` | `src/token.rs` (`enum TokenKind`, `struct Token`) |
| `nodelang/lexer.py` | `src/lexer.rs` |
| `nodelang/ast_nodes.py` | `src/ast.rs` (`enum Stmt`, `enum Expr`) |
| `nodelang/parser.py` | `src/parser.rs` |
| `nodelang/geometry.py` | `src/geometry.rs` (`struct Mesh`, `struct MeshPart`) |
| `nodelang/exporters.py` | `src/export.rs` (13 format 3D asli) |
| `nodelang/importers.py` | `src/import.rs` (7 format 3D asli) |
| `nodelang/cloner.py` | `src/cloner.rs` (11 kawasan tanpa pertindihan) |
| `nodelang/interpreter.py` | `src/eval.rs` & `src/builtins.rs` |
| `nodelang/lsp_server.py` | `src/lsp.rs` (LSP JSON-RPC 2.0) |
| `nodelang/server.py` | `src/server.rs` (pelayan HTTP NodeLang 3D Studio) |
| `nodelang/repl.py` & `__main__.py` | `src/main.rs` (`clap` / `rustyline`) |
