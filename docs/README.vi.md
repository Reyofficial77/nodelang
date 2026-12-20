<p align="center">
  <img src="../logo/node-banner.png" width="560" alt="NodeLang Banner">
</p>

# NodeLang (v0.1)

[English](../README.md) | [Bahasa Indonesia](README.id.md) | [Bahasa Melayu](README.ms.md) | **Tiếng Việt** | [简体中文](README.zh.md) | [Filipino](README.fil.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Español](README.es.md) | [Português](README.pt.md)

**NodeLang** là ngôn ngữ lập trình mô hình hóa 3D theo thủ tục (`.node`) hỗ trợ **13 định dạng xuất 3D gốc** (`.obj`+`.mtl`, `.glb`, `.gltf`, `.stl` nhị phân/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`) và **7 định dạng nhập gốc** (`.obj`, `.stl`, `.off`, `.ply`, `.glb`, `.gltf`, `.3mf`). Ngôn ngữ tích hợp **Template 3D** có thể tái sử dụng (`template`/`pub`/`import`), **nhân bản không chồng lấn** (`clone`/`count`/`area` với 11 kiểu bố cục), và **NodeLang 3D Studio** (`http://localhost:6969`). Phiên bản `v0.1` được viết bằng Python `3.10+` thuần (không phụ thuộc thư viện ngoài) với kiến trúc **Lexer → Parser → AST → Interpreter → Geometry Kernel → Exporters / Importers** để dễ dàng chuyển đổi 1:1 sang Rust ở `v1`.

> Các tệp nguyên mẫu cũ (`node.py`, `cube.py`, `cube.obj`) vẫn được giữ nguyên không thay đổi.

## Cài đặt (Windows, macOS, Linux)

Hãy đảm bảo bạn đã cài đặt **Python 3.10+**.

### Windows (PowerShell)
```powershell
.\install.ps1
# sau đó tải lại profile (hoặc mở terminal mới):
. $PROFILE
```

### macOS & Linux (`zsh` / `bash` / `fish`)
```sh
chmod +x install.sh
./install.sh
# sau đó tải lại shell profile (theo hướng dẫn từ trình cài đặt), ví dụ:
source ~/.zshrc   # macOS (mặc định zsh)
source ~/.bashrc  # Linux (mặc định bash)
```

### Thủ công (mọi hệ điều hành)
```sh
python3 -m pip install -e .        # Windows: python -m pip install -e .
nodelang install-shell             # tự nhận diện shell & cài smart wrapper
# hoặc chọn shell cụ thể:
nodelang install-shell --shell zsh # tùy chọn: bash, zsh, fish, powershell, pwsh
nodelang shell-hook bash           # chỉ in đoạn mã mà không ghi tệp
nodelang uninstall-shell           # gỡ bỏ wrapper an toàn
```

## Cách chạy

```sh
# Chạy tệp .node trực tiếp bằng smart wrapper `node`
node examples/cube.node
node examples/house.node
node examples/temple.node
node examples/dirt_field.node

# Mở NodeLang 3D Studio (xem trước thời gian thực & trình soạn thảo mã)
node server start

# Kiểm tra token và AST
node tokens examples/cube.node
node ast examples/cube.node

# Xem danh sách định dạng 3D được hỗ trợ
nodelang formats
nodelang formats --check .glb

# Chế độ tương tác (REPL)
nodelang repl
# hoặc chỉ cần:
nodelang

# Cách chạy trực tiếp không dùng wrapper
python -m nodelang examples/cube.node   # Linux/macOS: python3 -m nodelang ...

# Chạy toàn bộ unit & integration test
python -m unittest discover -s tests -v # Linux/macOS: python3 -m unittest ...
```

> **Lưu ý Node.js:** Smart wrapper (`bash`, `zsh`, `fish`, PowerShell, `pwsh`, và `node.cmd` cho CMD trong thư mục dự án) chỉ chuyển tiếp các lệnh `.node` (gồm cả `node run/tokens/ast <file>.node`) và `node server start/stop/status` tới `nodelang`. Mọi lệnh khác như `node -v`, `node app.js`, hay `npm` vẫn chạy trực tiếp qua Node.js (`nvm`, `fnm`, `volta`, Homebrew, hoặc Node hệ thống).

## Tiện ích mở rộng trình soạn thảo (VS Code & Zed)

### VS Code / Antigravity / Cursor (`editors/vscode/` & `.vscode/`)
Gói cài đặt sẵn mới nhất: **`editors/vscode/dist/nodelang-0.4.0.vsix`**

```powershell
# Build & cài trực tiếp vào VS Code
python editors/vscode/build_vsix.py --install
```

Hoặc cài thủ công trong VS Code: **Extensions** → **`...`** → **Install from VSIX...** → chọn `editors/vscode/dist/nodelang-0.4.0.vsix`.
*(Tùy chọn: bật bộ biểu tượng **"NodeLang Icons"** nếu theme biểu tượng hiện tại ghi đè logo `.node`.)*

Workspace này cũng kèm theo thư mục **`.vscode/`** (`settings.json`, `tasks.json`, `extensions.json`, `manifest.json`) để tệp `*.node` tự động được nhận diện là `nodelang`, bật tô màu ngữ nghĩa và tự động hoàn thành trong chuỗi `export("...")`, và nhấn `Ctrl+Shift+B` để chạy ngay tệp `.node` đang mở.

### Zed (`editors/zed/`)
Zed chỉ đọc manifest **`extension.toml`** (không phải `.vscode/manifest.json` / `package.json`). Tiện ích mở rộng Zed đầy đủ nằm trong **`editors/zed/`** (logo SVG vector `NodeLang Icons`, tô sáng cú pháp, và LSP `nodelang lsp`):

1. Mở **Zed** → nhấn `Ctrl+Shift+P` (macOS: `Cmd+Shift+P`) → chọn **`zed: install dev extension`**.
2. Chọn thư mục **`editors/zed`** (không chọn `.vscode`).
3. *(Tùy chọn)* Thêm `"semantic_tokens": "combined"` vào `settings.json` của Zed để bật đầy đủ tô màu ngữ nghĩa LSP, rồi chọn icon theme **`NodeLang Icons (Dark)`** / **`NodeLang Icons (Light)`**.

## Ví dụ nhanh

```node
// Phong cách pipeline thụt lề giống Python (tab / dấu cách sau ':')
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")

cube(4):
    move(4, 4, 4)
    name("kubus")
    export("out/cube.obj")
```

## Cú pháp cốt lõi

- **Biến / đối tượng**: `create x = 10` (hoặc bí danh `let x = 10`), gán lại `x = x + 5`
- **Kiểu dữ liệu**: số nguyên (`int`), số thực (`float`), chuỗi (`"..."`), boolean (`true`/`false`), `null`, danh sách (`[1, 2, 3]`), và `Mesh`
- **Chú thích**: `// dòng`, `# dòng`, `/* khối */`
- **Pipeline thụt lề** (khuyên dùng): kết thúc dòng bằng `:` rồi thụt lề (tab/dấu cách) ở các dòng tiếp theo (`a:\n    f(b)\n    g(c)` tương đương `g(f(a, b), c)`)
- **Pipeline 1 dòng** (tùy chọn / tương thích): `a -> f(b)` hoặc `a |> f(b)`
- **Tham số có tên**: `cylinder(radius: 0.5, height: 3)` hoặc `cylinder(radius = 0.5, height = 3)`
- **Toán tử**: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, `||`, `!` (toán tử `+` cũng gộp hai `Mesh` hoặc hai danh sách)
- **Điều kiện & vòng lặp**: `if / else if / else`, `for i in 0..6 { ... }`, `for i in 0..=6 { ... }`
- **Hàm**: `fn name(a, b = 1.0) { return ... }`

## Hàm tích hợp tiêu chuẩn

### Hình khối 3D cơ bản
| Hàm | Mô tả |
| --- | --- |
| `cube(size)` / `cube(w, h, d)` / `cube(width:, height:, depth:)` | Hình hộp/lập phương đặt tâm tại `(0, 0, 0)` |
| `sphere(radius=1, segments=16, rings=12)` | Hình cầu UV |
| `cylinder(radius=1, height=2, segments=24, radius_top=null)` | Hình trụ hoặc hình chóp cụt |
| `cone(radius=1, height=2, segments=24)` | Hình nón |
| `pyramid(base=1, height=1, sides=4)` | Hình chóp (`sides=4` có đáy vuông song song trục) |
| `plane(width=1, depth=1, subdivisions=1)` | Mặt phẳng XZ tại `y = 0` hướng `+Y` |

### Biến đổi & Cảnh
- `move(mesh, x=0, y=0, z=0)` (bí danh `translate`)
- `rotate(mesh, x=0, y=0, z=0)` (tính bằng độ, thứ tự `Rx → Ry → Rz`)
- `scale(mesh, x=1, y=null, z=null)` (1 tham số = đồng đều; tỷ lệ âm tự động đảo chiều winding để giữ pháp tuyến hướng ra ngoài)
- `name(mesh, label)` — đặt tên đối tượng (`o <label>` trong `.obj`, tên prim trong USD/glTF)
- `color(mesh, "#RRGGBB" | "yellow" | r, g, b)` — gán màu/vật liệu (hỗ trợ RGB `0..1` hoặc `0..255`; tự động xuất sang `.glb`/`.gltf`, `.obj`+`.mtl`, `.ply`, `.usda`, `.x3d`, `.scad`)
- `merge(...)` — gộp nhiều `Mesh` hoặc danh sách `Mesh`
- `group(label, ...)` — gộp và đặt tên
- `export(mesh, filename="output.obj", format=null)` — tự động xuất ra **13 định dạng 3D gốc** (`.obj`, `.glb`, `.gltf`, `.stl` nhị phân/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`)
- `load(filename)` — nhập mesh từ **7 định dạng 3D gốc**: **`.obj`**, **`.stl`** (nhị phân/ASCII), **`.off`**, **`.ply`**, **`.glb`**, **`.gltf`**, hoặc **`.3mf`**
- `info(mesh)` — in thông tin số đối tượng, đỉnh, mặt, và hộp giới hạn

Kiểm tra danh sách định dạng bằng CLI:
```sh
nodelang formats
nodelang formats --check .glb
```

Ví dụ xuất đa định dạng & nhập:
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

### Nhân bản & 11 kiểu vùng không chồng lấn
Sử dụng `clone(obj)` cùng với `count(n)` và `area(type, ...)`:
- `expand` (lan rộng như khối đất không va chạm), `grid`, `line`, `stack`, `wall`, `circle`, `spiral`, `hex`, `scatter`, `terrain`, `cube_grid`.

### NodeLang 3D Studio (`http://localhost:6969`)
```sh
node server start     # mở workspace, xem tệp 3D, sửa mã & xem trước thời gian thực
node server status
node server stop
```

### Toán học & Tiện ích
- Hằng số: `PI`, `pi`, `TAU`
- Hàm toán học: `sin`, `cos`, `tan`, `sqrt`, `abs`, `min`, `max`, `floor`, `ceil`, `round`, `pow`, `rad`, `deg`
- Tiện ích: `print`, `str`, `int`, `float`, `len`, `push`, `range`

## Kế hoạch chuyển đổi sang Rust (`v1`)

| Mô-đun Python (`v0.1`) | Tương đương Rust (`v1`) |
| --- | --- |
| `nodelang/errors.py` | `src/error.rs` (`Span`, `NodeLangError`) |
| `nodelang/tokens.py` | `src/token.rs` (`enum TokenKind`, `struct Token`) |
| `nodelang/lexer.py` | `src/lexer.rs` |
| `nodelang/ast_nodes.py` | `src/ast.rs` (`enum Stmt`, `enum Expr`) |
| `nodelang/parser.py` | `src/parser.rs` |
| `nodelang/geometry.py` | `src/geometry.rs` (`struct Mesh`, `struct MeshPart`) |
| `nodelang/exporters.py` | `src/export.rs` (13 định dạng 3D gốc) |
| `nodelang/importers.py` | `src/import.rs` (7 định dạng 3D gốc) |
| `nodelang/cloner.py` | `src/cloner.rs` (11 vùng bố cục không chồng lấn) |
| `nodelang/interpreter.py` | `src/eval.rs` & `src/builtins.rs` |
| `nodelang/lsp_server.py` | `src/lsp.rs` (LSP JSON-RPC 2.0) |
| `nodelang/server.py` | `src/server.rs` (máy chủ HTTP NodeLang 3D Studio) |
| `nodelang/repl.py` & `__main__.py` | `src/main.rs` (`clap` / `rustyline`) |
