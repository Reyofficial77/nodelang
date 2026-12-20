<p align="center">
  <img src="../logo/node-banner.png" width="560" alt="NodeLang Banner">
</p>

# NodeLang (v0.1)

[English](../README.md) | [Bahasa Indonesia](README.id.md) | [Bahasa Melayu](README.ms.md) | [Tiếng Việt](README.vi.md) | [简体中文](README.zh.md) | [Filipino](README.fil.md) | **日本語** | [한국어](README.ko.md) | [Español](README.es.md) | [Português](README.pt.md)

**NodeLang** は、**13 種類のネイティブ 3D エクスポート形式**（`.obj`+`.mtl`、`.glb`、`.gltf`、`.stl` バイナリ/ASCII、`.ply`、`.3mf`、`.dae`/`.collada`、`.usda`/`.usd`、`.off`、`.x3d`、`.dxf`、`.scad`、`.xyz`/`.pts`）と **7 種類のネイティブインポート形式**（`.obj`、`.stl`、`.off`、`.ply`、`.glb`、`.gltf`、`.3mf`）に対応するプロシージャル 3D モデリング向けプログラミング言語（`.node`）です。再利用可能な **3D テンプレート**（`template`/`pub`/`import`）、**重なりゼロのクローニング**（11 種類のレイアウトを備えた `clone`/`count`/`area`）、および **NodeLang 3D Studio**（`http://localhost:6969`）を搭載しています。`v0.1` は外部依存なしの純粋な Python `3.10+` で実装されており、`v1` での Rust への 1:1 移植を見据えて **Lexer → Parser → AST → Interpreter → Geometry Kernel → Exporters / Importers** の構成になっています。

> 旧プロトタイプファイル（`node.py`、`cube.py`、`cube.obj`）は変更せずに保持されています。

## インストール（Windows、macOS、Linux）

**Python 3.10+** がインストールされていることを確認してください。

### Windows (PowerShell)
```powershell
.\install.ps1
# その後プロファイルを再読み込み（または新しいターミナルを開く）：
. $PROFILE
```

### macOS & Linux (`zsh` / `bash` / `fish`)
```sh
chmod +x install.sh
./install.sh
# その後インストーラーの案内に従ってシェルプロファイルを再読み込み（例）：
source ~/.zshrc   # macOS（デフォルト zsh）
source ~/.bashrc  # Linux（デフォルト bash）
```

### 手動インストール（全 OS）
```sh
python3 -m pip install -e .        # Windows: python -m pip install -e .
nodelang install-shell             # シェルを自動検出してスマートラッパーを導入
# または特定のシェルを指定：
nodelang install-shell --shell zsh # 選択可：bash, zsh, fish, powershell, pwsh
nodelang shell-hook bash           # ファイルを書き込まずスニペットのみ出力
nodelang uninstall-shell           # ラッパーを安全に削除
```

## 使い方

```sh
# スマート `node` ラッパーで .node ファイルを直接実行
node examples/cube.node
node examples/house.node
node examples/temple.node
node examples/dirt_field.node

# NodeLang 3D Studio を起動（リアルタイムプレビュー＆コードエディタ）
node server start

# トークンと AST を確認
node tokens examples/cube.node
node ast examples/cube.node

# 対応 3D 形式の一覧を表示
nodelang formats
nodelang formats --check .glb

# 対話モード（REPL）
nodelang repl
# または：
nodelang

# ラッパーを使わない明示的な実行
python -m nodelang examples/cube.node   # Linux/macOS: python3 -m nodelang ...

# すべてのユニット＆統合テストを実行
python -m unittest discover -s tests -v # Linux/macOS: python3 -m unittest ...
```

> **Node.js に関する注意：** スマートラッパー（`bash`、`zsh`、`fish`、PowerShell、`pwsh`、およびプロジェクトフォルダ内の CMD 用 `node.cmd`）は、`.node` コマンド（`node run/tokens/ast <file>.node` を含む）と `node server start/stop/status` のみを `nodelang` に転送します。`node -v`、`node app.js`、`npm` などのその他のコマンドは、引き続き既存の Node.js（`nvm`、`fnm`、`volta`、Homebrew、またはシステム Node）で直接実行されます。

## エディタ拡張機能（VS Code & Zed）

### VS Code / Antigravity / Cursor（`editors/vscode/` & `.vscode/`）
最新のインストール用パッケージ：**`editors/vscode/dist/nodelang-0.4.0.vsix`**

```powershell
# ビルドして VS Code へ直接インストール
python editors/vscode/build_vsix.py --install
```

または VS Code から手動インストール：**Extensions** → **`...`** → **Install from VSIX...** → `editors/vscode/dist/nodelang-0.4.0.vsix` を選択。
*（任意：現在のアイコンテーマが `.node` ロゴを上書きする場合は、**"NodeLang Icons"** ファイルアイコンテーマを有効にしてください。）*

このワークスペースには **`.vscode/`**（`settings.json`、`tasks.json`、`extensions.json`、`manifest.json`）も含まれているため、`*.node` が自動的に `nodelang` として認識され、`export("...")` 文字列内のセマンティックハイライトと自動補完が有効になり、`Ctrl+Shift+B` で開いている `.node` ファイルを即座に実行できます。

### Zed（`editors/zed/`）
Zed は **`extension.toml`** マニフェストのみを読み込みます（`.vscode/manifest.json` / `package.json` ではありません）。完全な Zed 拡張機能は **`editors/zed/`** に用意されています（ベクター SVG `NodeLang Icons`、シンタックスハイライト、`nodelang lsp`）：

1. **Zed** を開く → `Ctrl+Shift+P`（macOS：`Cmd+Shift+P`）を押す → **`zed: install dev extension`** を選択。
2. **`editors/zed`** フォルダを選択（`.vscode` ではない点に注意）。
3. *（任意）* Zed の `settings.json` に `"semantic_tokens": "combined"` を追加すると LSP セマンティックカラーが完全に有効になります。その後 **`NodeLang Icons (Dark)`** / **`NodeLang Icons (Light)`** を選択してください。

## クイック例

```node
// Python 風のインデントパイプライン（':' の後にタブ / スペース）
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")

cube(4):
    move(4, 4, 4)
    name("kubus")
    export("out/cube.obj")
```

## 基本構文

- **変数 / オブジェクト**：`create x = 10`（別名 `let x = 10`）、再代入 `x = x + 5`
- **データ型**：整数、浮動小数点、文字列（`"..."`）、真偽値（`true`/`false`）、`null`、リスト（`[1, 2, 3]`）、`Mesh`
- **コメント**：`// 行コメント`、`# 行コメント`、`/* ブロックコメント */`
- **インデントパイプライン**（推奨）：行末を `:` にし、後続行をインデント（タブ/スペース）します（`a:\n    f(b)\n    g(c)` は `g(f(a, b), c)` と等価）
- **1 行パイプライン**（任意 / 互換用）：`a -> f(b)` または `a |> f(b)`
- **名前付き引数**：`cylinder(radius: 0.5, height: 3)` または `cylinder(radius = 0.5, height = 3)`
- **演算子**：`+`、`-`、`*`、`/`、`%`、`==`、`!=`、`<`、`<=`、`>`、`>=`、`&&`、`||`、`!`（`+` は 2 つの `Mesh` またはリストも結合可能）
- **分岐とループ**：`if / else if / else`、`for i in 0..6 { ... }`、`for i in 0..=6 { ... }`
- **関数**：`fn name(a, b = 1.0) { return ... }`

## 標準組み込み関数

### 3D プリミティブ
| 関数 | 説明 |
| --- | --- |
| `cube(size)` / `cube(w, h, d)` / `cube(width:, height:, depth:)` | `(0, 0, 0)` を中心とする直方体/立方体 |
| `sphere(radius=1, segments=16, rings=12)` | UV 球 |
| `cylinder(radius=1, height=2, segments=24, radius_top=null)` | 円柱または円錐台 |
| `cone(radius=1, height=2, segments=24)` | 円錐 |
| `pyramid(base=1, height=1, sides=4)` | 角錐（`sides=4` は軸に揃った正方形底面） |
| `plane(width=1, depth=1, subdivisions=1)` | `y = 0` 上で `+Y` を向く XZ 平面 |

### 変換＆シーン
- `move(mesh, x=0, y=0, z=0)`（別名 `translate`）
- `rotate(mesh, x=0, y=0, z=0)`（度数法、順序 `Rx → Ry → Rz`）
- `scale(mesh, x=1, y=null, z=null)`（単一引数 = 等方スケール；負のスケールは法線を外向きに保つため自動でワインディングを反転）
- `name(mesh, label)` — オブジェクト名を設定（`.obj` では `o <label>`、USD/glTF では prim 名）
- `color(mesh, "#RRGGBB" | "yellow" | r, g, b)` — 色/マテリアルを設定（RGB `0..1` または `0..255` に対応；`.glb`/`.gltf`、`.obj`+`.mtl`、`.ply`、`.usda`、`.x3d`、`.scad` へ自動保存）
- `merge(...)` — 複数の `Mesh` または `Mesh` のリストを結合
- `group(label, ...)` — 結合して名前を付与
- `export(mesh, filename="output.obj", format=null)` — **13 種類のネイティブ 3D 形式**へ自動エクスポート（`.obj`、`.glb`、`.gltf`、`.stl` バイナリ/ASCII、`.ply`、`.3mf`、`.dae`/`.collada`、`.usda`/`.usd`、`.off`、`.x3d`、`.dxf`、`.scad`、`.xyz`/`.pts`）
- `load(filename)` — **7 種類のネイティブ 3D 形式**からメッシュを読み込み：**`.obj`**、**`.stl`**（バイナリ/ASCII）、**`.off`**、**`.ply`**、**`.glb`**、**`.gltf`**、**`.3mf`**
- `info(mesh)` — オブジェクト数、頂点数、面数、バウンディングボックスを表示

CLI で対応形式を確認：
```sh
nodelang formats
nodelang formats --check .glb
```

マルチ形式エクスポート＆インポート例：
```node
create meja = load("models/meja.obj"):
    move(0, 0.5, 0)
    export("out/meja.glb")
    export("out/meja.stl", format: "stl_ascii")
    export("out/meja.3mf")
```

### 3D テンプレート（`template`、`pub`、`import`）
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

### クローニングと 11 種類の重なり防止エリア
`clone(obj)` を `count(n)` および `area(type, ...)` と組み合わせて使用します：
- `expand`（土ブロックのように重ならず外側へ拡散）、`grid`、`line`、`stack`、`wall`、`circle`、`spiral`、`hex`、`scatter`、`terrain`、`cube_grid`。

### NodeLang 3D Studio（`http://localhost:6969`）
```sh
node server start     # ワークスペース、3D ファイル、コードエディタ＆リアルタイムプレビューを開く
node server status
node server stop
```

### 数学＆ユーティリティ
- 定数：`PI`、`pi`、`TAU`
- 数学関数：`sin`、`cos`、`tan`、`sqrt`、`abs`、`min`、`max`、`floor`、`ceil`、`round`、`pow`、`rad`、`deg`
- ユーティリティ：`print`、`str`、`int`、`float`、`len`、`push`、`range`

## Rust 移植計画（`v1`）

| Python モジュール（`v0.1`） | Rust 対応モジュール（`v1`） |
| --- | --- |
| `nodelang/errors.py` | `src/error.rs`（`Span`, `NodeLangError`） |
| `nodelang/tokens.py` | `src/token.rs`（`enum TokenKind`, `struct Token`） |
| `nodelang/lexer.py` | `src/lexer.rs` |
| `nodelang/ast_nodes.py` | `src/ast.rs`（`enum Stmt`, `enum Expr`） |
| `nodelang/parser.py` | `src/parser.rs` |
| `nodelang/geometry.py` | `src/geometry.rs`（`struct Mesh`, `struct MeshPart`） |
| `nodelang/exporters.py` | `src/export.rs`（13 ネイティブ 3D 形式） |
| `nodelang/importers.py` | `src/import.rs`（7 ネイティブ 3D 形式） |
| `nodelang/cloner.py` | `src/cloner.rs`（11 重なりゼロエリア） |
| `nodelang/interpreter.py` | `src/eval.rs` & `src/builtins.rs` |
| `nodelang/lsp_server.py` | `src/lsp.rs`（LSP JSON-RPC 2.0） |
| `nodelang/server.py` | `src/server.rs`（NodeLang 3D Studio HTTP サーバー） |
| `nodelang/repl.py` & `__main__.py` | `src/main.rs`（`clap` / `rustyline`） |
