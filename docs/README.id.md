<p align="center">
  <img src="../logo/node-banner.png" width="560" alt="NodeLang Banner">
</p>

# NodeLang (v0.1)

[English](../README.md) | **Bahasa Indonesia** | [Bahasa Melayu](README.ms.md) | [Tiếng Việt](README.vi.md) | [简体中文](README.zh.md) | [Filipino](README.fil.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Español](README.es.md) | [Português](README.pt.md)

**NodeLang** adalah bahasa pemrograman khusus pemodelan 3D prosedural (`.node`) yang mendukung **13 format ekspor 3D native** (`.obj`+`.mtl`, `.glb`, `.gltf`, `.stl` binary/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`) dan **7 format impor native** (`.obj`, `.stl`, `.off`, `.ply`, `.glb`, `.gltf`, `.3mf`). Bahasa ini dilengkapi **Template 3D** (`template`/`pub`/`import`), **cloning anti-tabrakan** (`clone`/`count`/`area` dengan 11 tipe tata letak), serta **NodeLang 3D Studio** (`http://localhost:6969`). Versi `v0.1` dibangun dengan Python `3.10+` murni (tanpa dependency eksternal) dan dirancang dengan arsitektur **Lexer → Parser → AST → Interpreter → Geometry Kernel → Exporters / Importers** agar mudah diporting 1:1 ke Rust pada `v1`.

> File prototipe lama (`node.py`, `cube.py`, `cube.obj`) tetap dipertahankan tanpa perubahan.

## Instalasi (Windows, macOS, Linux)

Pastikan **Python 3.10+** sudah terpasang.

### Windows (PowerShell)
```powershell
.\install.ps1
# lalu reload profile (atau buka terminal baru):
. $PROFILE
```

### macOS & Linux (`zsh` / `bash` / `fish`)
```sh
chmod +x install.sh
./install.sh
# lalu reload shell profile (sesuai output installer), misalnya:
source ~/.zshrc   # macOS (default zsh)
source ~/.bashrc  # Linux (default bash)
```

### Manual (semua OS)
```sh
python3 -m pip install -e .        # Windows: python -m pip install -e .
nodelang install-shell             # auto-detect shell & pasang smart wrapper
# atau pilih shell tertentu:
nodelang install-shell --shell zsh # pilihan: bash, zsh, fish, powershell, pwsh
nodelang shell-hook bash           # hanya cetak snippet tanpa menulis file
nodelang uninstall-shell           # hapus wrapper dengan aman
```

## Cara Menjalankan

```sh
# Jalankan file .node langsung dengan smart wrapper `node`
node examples/cube.node
node examples/house.node
node examples/temple.node
node examples/dirt_field.node

# Buka NodeLang 3D Studio (preview realtime & editor kode)
node server start

# Inspeksi token dan AST
node tokens examples/cube.node
node ast examples/cube.node

# Lihat daftar format 3D yang didukung
nodelang formats
nodelang formats --check .glb

# Mode interaktif (REPL)
nodelang repl
# atau cukup:
nodelang

# Alternatif eksplisit tanpa wrapper
python -m nodelang examples/cube.node   # Linux/macOS: python3 -m nodelang ...

# Jalankan semua unit & integration test
python -m unittest discover -s tests -v # Linux/macOS: python3 -m unittest ...
```

> **Catatan Node.js:** Smart wrapper (`bash`, `zsh`, `fish`, PowerShell, `pwsh`, dan `node.cmd` untuk CMD di folder proyek) hanya meneruskan argumen `.node` (termasuk `node run/tokens/ast <file>.node`) dan `node server start/stop/status` ke `nodelang`. Perintah lain seperti `node -v`, `node app.js`, atau `npm` tetap dijalankan langsung oleh executable Node.js (`nvm`, `fnm`, `volta`, Homebrew, maupun system Node).

## Extension Editor (VS Code & Zed)

### VS Code / Antigravity / Cursor (`editors/vscode/` & `.vscode/`)
File paket siap pasang terbaru: **`editors/vscode/dist/nodelang-0.4.0.vsix`**

```powershell
# Build & langsung install ke VS Code
python editors/vscode/build_vsix.py --install
```

Atau pasang manual di VS Code: **Extensions** → **`...`** → **Install from VSIX...** → pilih `editors/vscode/dist/nodelang-0.4.0.vsix`.
*(Opsional: aktifkan file icon theme **"NodeLang Icons"** bila tema ikon aktif menimpa logo `.node`.)*

Workspace ini juga menyertakan folder **`.vscode/`** (`settings.json`, `tasks.json`, `extensions.json`, `manifest.json`) sehingga file `*.node` otomatis dikenali sebagai `nodelang`, semantic highlighting & autocomplete di dalam string `export("...")` aktif, dan menekan `Ctrl+Shift+B` langsung menjalankan file `.node` yang sedang dibuka.

### Zed (`editors/zed/`)
Zed hanya membaca manifest **`extension.toml`** (bukan `.vscode/manifest.json` / `package.json`). Extension Zed lengkap tersedia di **`editors/zed/`** (logo SVG vektor `NodeLang Icons`, syntax highlighting, dan LSP `nodelang lsp`):

1. Buka **Zed** → tekan `Ctrl+Shift+P` (macOS: `Cmd+Shift+P`) → pilih **`zed: install dev extension`**.
2. Pilih folder **`editors/zed`** (bukan `.vscode`).
3. *(Opsional)* Tambahkan `"semantic_tokens": "combined"` di `settings.json` Zed agar pewarnaan semantic LSP aktif penuh, lalu pilih icon theme **`NodeLang Icons (Dark)`** / **`NodeLang Icons (Light)`**.

## Contoh Singkat

```node
// Gaya utama mirip Python (indentasi / tab setelah ':')
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")

cube(4):
    move(4, 4, 4)
    name("kubus")
    export("out/cube.obj")
```

## Sintaks Utama

- **Variabel / objek**: `create x = 10` (atau alias `let x = 10`), reassignment `x = x + 5`
- **Tipe data**: integer, float, string (`"..."`), boolean (`true`/`false`), `null`, list (`[1, 2, 3]`), dan `Mesh`
- **Komentar**: `// baris`, `# baris`, `/* blok */`
- **Pipeline berindentasi** (direkomendasikan): akhiri baris dengan `:` lalu indentasi (tab/spasi) di baris berikutnya (`a:\n    f(b)\n    g(c)` setara dengan `g(f(a, b), c)`)
- **Pipeline 1-baris** (opsional / kompatibilitas): `a -> f(b)` atau `a |> f(b)`
- **Argumen bernama**: `cylinder(radius: 0.5, height: 3)` atau `cylinder(radius = 0.5, height = 3)`
- **Operator**: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, `||`, `!` (operator `+` juga menggabungkan dua `Mesh` atau dua list)
- **Percabangan & perulangan**: `if / else if / else`, `for i in 0..6 { ... }`, `for i in 0..=6 { ... }`
- **Fungsi**: `fn nama(a, b = 1.0) { return ... }`

## Built-in Standar

### Primitif 3D
| Fungsi | Deskripsi |
| --- | --- |
| `cube(size)` / `cube(w, h, d)` / `cube(width:, height:, depth:)` | Balok/kubus terpusat di `(0, 0, 0)` |
| `sphere(radius=1, segments=16, rings=12)` | Bola UV |
| `cylinder(radius=1, height=2, segments=24, radius_top=null)` | Silinder atau frustum |
| `cone(radius=1, height=2, segments=24)` | Kerucut |
| `pyramid(base=1, height=1, sides=4)` | Piramida (`sides=4` beralas persegi sejajar sumbu) |
| `plane(width=1, depth=1, subdivisions=1)` | Bidang XZ pada `y = 0` menghadap `+Y` |

### Transformasi & Scene
- `move(mesh, x=0, y=0, z=0)` (alias `translate`)
- `rotate(mesh, x=0, y=0, z=0)` (dalam derajat, urutan `Rx → Ry → Rz`)
- `scale(mesh, x=1, y=null, z=null)` (skala tunggal = seragam; skala negatif otomatis membalik winding agar normal tetap ke luar)
- `name(mesh, label)` — memberi nama objek (`o <label>` di `.obj`, nama prim di USD/glTF)
- `color(mesh, "#RRGGBB" | "yellow" | r, g, b)` — memberi warna/material pada objek (mendukung RGB `0..1` atau `0..255`; otomatis ikut tersimpan ke `.glb`/`.gltf`, `.obj`+`.mtl`, `.ply`, `.usda`, `.x3d`, `.scad`)
- `merge(...)` — menggabungkan beberapa `Mesh` atau list `Mesh`
- `group(label, ...)` — menggabungkan lalu memberi nama
- `export(mesh, filename="output.obj", format=null)` — ekspor otomatis ke **13 format 3D native** (`.obj`, `.glb`, `.gltf`, `.stl` binary/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`)
- `load(filename)` — memuat mesh dari **7 format 3D native**: **`.obj`**, **`.stl`** (binary/ASCII), **`.off`**, **`.ply`**, **`.glb`**, **`.gltf`**, atau **`.3mf`**
- `info(mesh)` — menampilkan ringkasan jumlah objek, vertex, face, dan bounds

Cek daftar format lewat CLI:
```sh
nodelang formats
nodelang formats --check .glb
```

Contoh ekspor multi-format & impor:
```node
create meja = load("models/meja.obj"):
    move(0, 0.5, 0)
    export("out/meja.glb")
    export("out/meja.stl", format: "stl_ascii")
    export("out/meja.3mf")
```

### Template 3D (`template`, `pub`, `import`)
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

### Cloning & 11 Tipe Area Anti-Tabrakan
Gunakan `clone(obj)` bersama `count(n)` dan `area(tipe, ...)`:
- `expand` (menyebar seperti dirt block tanpa tumpang tindih), `grid`, `line`, `stack`, `wall`, `circle`, `spiral`, `hex`, `scatter`, `terrain`, `cube_grid`.

### NodeLang 3D Studio (`http://localhost:6969`)
```sh
node server start     # buka workspace, file 3D, editor kode & preview realtime
node server status
node server stop
```

### Matematika & Utilitas
- Konstanta: `PI`, `pi`, `TAU`
- Fungsi math: `sin`, `cos`, `tan`, `sqrt`, `abs`, `min`, `max`, `floor`, `ceil`, `round`, `pow`, `rad`, `deg`
- Utilitas: `print`, `str`, `int`, `float`, `len`, `push`, `range`

## Rencana Porting ke Rust (`v1`)

| Modul Python (`v0.1`) | Padanan Rust (`v1`) |
| --- | --- |
| `nodelang/errors.py` | `src/error.rs` (`Span`, `NodeLangError`) |
| `nodelang/tokens.py` | `src/token.rs` (`enum TokenKind`, `struct Token`) |
| `nodelang/lexer.py` | `src/lexer.rs` |
| `nodelang/ast_nodes.py` | `src/ast.rs` (`enum Stmt`, `enum Expr`) |
| `nodelang/parser.py` | `src/parser.rs` |
| `nodelang/geometry.py` | `src/geometry.rs` (`struct Mesh`, `struct MeshPart`) |
| `nodelang/exporters.py` | `src/export.rs` (13 format 3D native) |
| `nodelang/importers.py` | `src/import.rs` (7 format 3D native) |
| `nodelang/cloner.py` | `src/cloner.rs` (11 area anti-tabrakan) |
| `nodelang/interpreter.py` | `src/eval.rs` & `src/builtins.rs` |
| `nodelang/lsp_server.py` | `src/lsp.rs` (LSP JSON-RPC 2.0) |
| `nodelang/server.py` | `src/server.rs` (HTTP server NodeLang 3D Studio) |
| `nodelang/repl.py` & `__main__.py` | `src/main.rs` (`clap` / `rustyline`) |
