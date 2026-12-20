<p align="center">
  <img src="../logo/node-banner.png" width="560" alt="NodeLang Banner">
</p>

# NodeLang (v0.1)

[English](../README.md) | [Bahasa Indonesia](README.id.md) | [Bahasa Melayu](README.ms.md) | [Tiếng Việt](README.vi.md) | **简体中文** | [Filipino](README.fil.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Español](README.es.md) | [Português](README.pt.md)

**NodeLang** 是一门面向程序化 3D 建模的编程语言（`.node`），原生支持 **13 种 3D 导出格式**（`.obj`+`.mtl`、`.glb`、`.gltf`、`.stl` 二进制/ASCII、`.ply`、`.3mf`、`.dae`/`.collada`、`.usda`/`.usd`、`.off`、`.x3d`、`.dxf`、`.scad`、`.xyz`/`.pts`）以及 **7 种原生导入格式**（`.obj`、`.stl`、`.off`、`.ply`、`.glb`、`.gltf`、`.3mf`）。内置可复用的 **3D 模板**（`template`/`pub`/`import`）、**无重叠克隆**（`clone`/`count`/`area`，提供 11 种布局类型）以及 **NodeLang 3D Studio**（`http://localhost:6969`）。`v0.1` 采用纯 Python `3.10+` 编写（零外部依赖），并按 **Lexer → Parser → AST → Interpreter → Geometry Kernel → Exporters / Importers** 架构设计，便于在 `v1` 1:1 移植到 Rust。

> 旧原型文件（`node.py`、`cube.py`、`cube.obj`）保持原样未修改。

## 安装（Windows、macOS、Linux）

请确保已安装 **Python 3.10+**。

### Windows (PowerShell)
```powershell
.\install.ps1
# 然后重新加载配置（或打开新终端）：
. $PROFILE
```

### macOS & Linux (`zsh` / `bash` / `fish`)
```sh
chmod +x install.sh
./install.sh
# 然后按安装器提示重新加载 shell 配置，例如：
source ~/.zshrc   # macOS（默认 zsh）
source ~/.bashrc  # Linux（默认 bash）
```

### 手动安装（全平台）
```sh
python3 -m pip install -e .        # Windows: python -m pip install -e .
nodelang install-shell             # 自动检测 shell 并安装智能包装器
# 或指定特定 shell：
nodelang install-shell --shell zsh # 可选：bash, zsh, fish, powershell, pwsh
nodelang shell-hook bash           # 仅打印脚本片段，不写入文件
nodelang uninstall-shell           # 安全移除包装器
```

## 运行方式

```sh
# 使用智能 `node` 包装器直接运行 .node 文件
node examples/cube.node
node examples/house.node
node examples/temple.node
node examples/dirt_field.node

# 启动 NodeLang 3D Studio（实时预览与代码编辑器）
node server start

# 检查 token 与 AST
node tokens examples/cube.node
node ast examples/cube.node

# 查看支持的 3D 格式
nodelang formats
nodelang formats --check .glb

# 交互式模式（REPL）
nodelang repl
# 或直接运行：
nodelang

# 不使用包装器的显式运行方式
python -m nodelang examples/cube.node   # Linux/macOS: python3 -m nodelang ...

# 运行全部单元与集成测试
python -m unittest discover -s tests -v # Linux/macOS: python3 -m unittest ...
```

> **Node.js 说明：** 智能包装器（`bash`、`zsh`、`fish`、PowerShell、`pwsh`，以及项目目录中供 CMD 使用的 `node.cmd`）仅将 `.node` 命令（包括 `node run/tokens/ast <file>.node`）和 `node server start/stop/status` 转发给 `nodelang`。其他命令（如 `node -v`、`node app.js`、`npm`）仍由 Node.js 可执行文件（`nvm`、`fnm`、`volta`、Homebrew 或系统 Node）直接执行。

## 编辑器扩展（VS Code & Zed）

### VS Code / Antigravity / Cursor（`editors/vscode/` & `.vscode/`）
最新可直接安装的安装包：**`editors/vscode/dist/nodelang-0.4.0.vsix`**

```powershell
# 构建并直接安装到 VS Code
python editors/vscode/build_vsix.py --install
```

或在 VS Code 中手动安装：**Extensions** → **`...`** → **Install from VSIX...** → 选择 `editors/vscode/dist/nodelang-0.4.0.vsix`。
*（可选：若当前图标主题覆盖了 `.node` 图标，可启用 **"NodeLang Icons"** 文件图标主题。）*

本工作区还包含 **`.vscode/`**（`settings.json`、`tasks.json`、`extensions.json`、`manifest.json`），可将 `*.node` 自动识别为 `nodelang`，开启 `export("...")` 字符串内的语义高亮和自动补全，并支持按 `Ctrl+Shift+B` 直接运行当前打开的 `.node` 文件。

### Zed（`editors/zed/`）
Zed 仅读取 **`extension.toml`** 清单（不读取 `.vscode/manifest.json` / `package.json`）。完整的 Zed 扩展位于 **`editors/zed/`**（包含矢量 SVG `NodeLang Icons`、语法高亮和 `nodelang lsp`）：

1. 打开 **Zed** → 按 `Ctrl+Shift+P`（macOS：`Cmd+Shift+P`）→ 选择 **`zed: install dev extension`**。
2. 选择 **`editors/zed`** 目录（而非 `.vscode`）。
3. *（可选）* 在 Zed 的 `settings.json` 中添加 `"semantic_tokens": "combined"` 以启用完整 LSP 语义着色，然后选择图标主题 **`NodeLang Icons (Dark)`** / **`NodeLang Icons (Light)`**。

## 快速示例

```node
// 类似 Python 的缩进管道风格（':' 后使用 tab / 空格）
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")

cube(4):
    move(4, 4, 4)
    name("kubus")
    export("out/cube.obj")
```

## 核心语法

- **变量 / 对象**：`create x = 10`（或别名 `let x = 10`），重新赋值 `x = x + 5`
- **数据类型**：整数、浮点数、字符串（`"..."`）、布尔值（`true`/`false`）、`null`、列表（`[1, 2, 3]`）以及 `Mesh`
- **注释**：`// 行注释`、`# 行注释`、`/* 块注释 */`
- **缩进管道**（推荐）：以 `:` 结尾并在后续行缩进（tab/空格），`a:\n    f(b)\n    g(c)` 等价于 `g(f(a, b), c)`
- **单行管道**（可选/兼容）：`a -> f(b)` 或 `a |> f(b)`
- **命名参数**：`cylinder(radius: 0.5, height: 3)` 或 `cylinder(radius = 0.5, height = 3)`
- **运算符**：`+`、`-`、`*`、`/`、`%`、`==`、`!=`、`<`、`<=`、`>`、`>=`、`&&`、`||`、`!`（`+` 也可用于合并两个 `Mesh` 或两个列表）
- **分支与循环**：`if / else if / else`、`for i in 0..6 { ... }`、`for i in 0..=6 { ... }`
- **函数**：`fn name(a, b = 1.0) { return ... }`

## 标准内置函数

### 3D 基本几何体
| 函数 | 说明 |
| --- | --- |
| `cube(size)` / `cube(w, h, d)` / `cube(width:, height:, depth:)` | 以 `(0, 0, 0)` 为中心的立方体/长方体 |
| `sphere(radius=1, segments=16, rings=12)` | UV 球体 |
| `cylinder(radius=1, height=2, segments=24, radius_top=null)` | 圆柱或圆台 |
| `cone(radius=1, height=2, segments=24)` | 圆锥 |
| `pyramid(base=1, height=1, sides=4)` | 棱锥（`sides=4` 时为轴对齐正方形底面） |
| `plane(width=1, depth=1, subdivisions=1)` | 位于 `y = 0`、朝向 `+Y` 的 XZ 平面 |

### 变换与场景
- `move(mesh, x=0, y=0, z=0)`（别名 `translate`）
- `rotate(mesh, x=0, y=0, z=0)`（单位为度，顺序 `Rx → Ry → Rz`）
- `scale(mesh, x=1, y=null, z=null)`（单参数 = 等比缩放；负缩放会自动反转绕序以保持法线朝外）
- `name(mesh, label)` — 设置对象名称（`.obj` 中的 `o <label>`，USD/glTF 中的 prim 名称）
- `color(mesh, "#RRGGBB" | "yellow" | r, g, b)` — 设置颜色/材质（支持 RGB `0..1` 或 `0..255`；自动导出到 `.glb`/`.gltf`、`.obj`+`.mtl`、`.ply`、`.usda`、`.x3d`、`.scad`）
- `merge(...)` — 合并多个 `Mesh` 或 `Mesh` 列表
- `group(label, ...)` — 合并并命名
- `export(mesh, filename="output.obj", format=null)` — 自动导出为 **13 种原生 3D 格式**（`.obj`、`.glb`、`.gltf`、`.stl` 二进制/ASCII、`.ply`、`.3mf`、`.dae`/`.collada`、`.usda`/`.usd`、`.off`、`.x3d`、`.dxf`、`.scad`、`.xyz`/`.pts`）
- `load(filename)` — 从 **7 种原生 3D 格式**导入网格：**`.obj`**、**`.stl`**（二进制/ASCII）、**`.off`**、**`.ply`**、**`.glb`**、**`.gltf`** 或 **`.3mf`**
- `info(mesh)` — 打印对象数、顶点数、面数和包围盒信息

通过 CLI 查看格式列表：
```sh
nodelang formats
nodelang formats --check .glb
```

多格式导出与导入示例：
```node
create meja = load("models/meja.obj"):
    move(0, 0.5, 0)
    export("out/meja.glb")
    export("out/meja.stl", format: "stl_ascii")
    export("out/meja.3mf")
```

### 3D 模板（`template`、`pub`、`import`）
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

### 克隆与 11 种无重叠布局区域
将 `clone(obj)` 与 `count(n)`、`area(type, ...)` 搭配使用：
- `expand`（像泥土方块一样向外无重叠扩展）、`grid`、`line`、`stack`、`wall`、`circle`、`spiral`、`hex`、`scatter`、`terrain`、`cube_grid`。

### NodeLang 3D Studio（`http://localhost:6969`）
```sh
node server start     # 打开工作区、浏览 3D 文件、编辑代码并实时预览
node server status
node server stop
```

### 数学与工具函数
- 常量：`PI`、`pi`、`TAU`
- 数学函数：`sin`、`cos`、`tan`、`sqrt`、`abs`、`min`、`max`、`floor`、`ceil`、`round`、`pow`、`rad`、`deg`
- 工具函数：`print`、`str`、`int`、`float`、`len`、`push`、`range`

## Rust 移植计划（`v1`）

| Python 模块（`v0.1`） | Rust 对应模块（`v1`） |
| --- | --- |
| `nodelang/errors.py` | `src/error.rs`（`Span`, `NodeLangError`） |
| `nodelang/tokens.py` | `src/token.rs`（`enum TokenKind`, `struct Token`） |
| `nodelang/lexer.py` | `src/lexer.rs` |
| `nodelang/ast_nodes.py` | `src/ast.rs`（`enum Stmt`, `enum Expr`） |
| `nodelang/parser.py` | `src/parser.rs` |
| `nodelang/geometry.py` | `src/geometry.rs`（`struct Mesh`, `struct MeshPart`） |
| `nodelang/exporters.py` | `src/export.rs`（13 种原生 3D 格式） |
| `nodelang/importers.py` | `src/import.rs`（7 种原生 3D 格式） |
| `nodelang/cloner.py` | `src/cloner.rs`（11 种无重叠区域布局） |
| `nodelang/interpreter.py` | `src/eval.rs` & `src/builtins.rs` |
| `nodelang/lsp_server.py` | `src/lsp.rs`（LSP JSON-RPC 2.0） |
| `nodelang/server.py` | `src/server.rs`（NodeLang 3D Studio HTTP 服务器） |
| `nodelang/repl.py` & `__main__.py` | `src/main.rs`（`clap` / `rustyline`） |
