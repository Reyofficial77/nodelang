<p align="center">
  <img src="../logo/node-banner.png" width="560" alt="NodeLang Banner">
</p>

# NodeLang (v0.1)

[English](../README.md) | [Bahasa Indonesia](README.id.md) | [Bahasa Melayu](README.ms.md) | [Tiếng Việt](README.vi.md) | [简体中文](README.zh.md) | [Filipino](README.fil.md) | [日本語](README.ja.md) | **한국어** | [Español](README.es.md) | [Português](README.pt.md)

**NodeLang**은 **13가지 네이티브 3D 내보내기 형식**(`.obj`+`.mtl`, `.glb`, `.gltf`, `.stl` 바이너리/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`)과 **7가지 네이티브 가져오기 형식**(`.obj`, `.stl`, `.off`, `.ply`, `.glb`, `.gltf`, `.3mf`)을 지원하는 절차적 3D 모델링 프로그래밍 언어(`.node`)입니다. 재사용 가능한 **3D 템플릿**(`template`/`pub`/`import`), **겹침 없는 복제**(11가지 레이아웃의 `clone`/`count`/`area`), **NodeLang 3D Studio**(`http://localhost:6969`)를 내장하고 있습니다. `v0.1`은 외부 의존성 없는 순수 Python `3.10+`로 구현되었으며, `v1`에서 Rust로 1:1 포팅하기 쉽도록 **Lexer → Parser → AST → Interpreter → Geometry Kernel → Exporters / Importers** 구조로 설계되었습니다.

> 기존 프로토타입 파일(`node.py`, `cube.py`, `cube.obj`)은 변경 없이 그대로 유지됩니다.

## 설치 (Windows, macOS, Linux)

**Python 3.10+**가 설치되어 있는지 확인하세요.

### Windows (PowerShell)
```powershell
.\install.ps1
# 그런 다음 프로필을 다시 로드(또는 새 터미널 열기):
. $PROFILE
```

### macOS & Linux (`zsh` / `bash` / `fish`)
```sh
chmod +x install.sh
./install.sh
# 설치 프로그램 안내에 따라 셸 프로필을 다시 로드(예):
source ~/.zshrc   # macOS (기본 zsh)
source ~/.bashrc  # Linux (기본 bash)
```

### 수동 설치 (모든 OS)
```sh
python3 -m pip install -e .        # Windows: python -m pip install -e .
nodelang install-shell             # 셸 자동 감지 및 스마트 래퍼 설치
# 또는 특정 셸 선택:
nodelang install-shell --shell zsh # 옵션: bash, zsh, fish, powershell, pwsh
nodelang shell-hook bash           # 파일 쓰기 없이 스니펫만 출력
nodelang uninstall-shell           # 래퍼 안전 제거
```

## 실행 방법

```sh
# 스마트 `node` 래퍼로 .node 파일 직접 실행
node examples/cube.node
node examples/house.node
node examples/temple.node
node examples/dirt_field.node

# NodeLang 3D Studio 실행 (실시간 미리보기 및 코드 편집기)
node server start

# 토큰 및 AST 확인
node tokens examples/cube.node
node ast examples/cube.node

# 지원 3D 형식 목록 확인
nodelang formats
nodelang formats --check .glb

# 대화형 모드 (REPL)
nodelang repl
# 또는 간단히:
nodelang

# 래퍼 없이 명시적으로 실행
python -m nodelang examples/cube.node   # Linux/macOS: python3 -m nodelang ...

# 모든 단위 및 통합 테스트 실행
python -m unittest discover -s tests -v # Linux/macOS: python3 -m unittest ...
```

> **Node.js 참고:** 스마트 래퍼(`bash`, `zsh`, `fish`, PowerShell, `pwsh`, 프로젝트 폴더 내 CMD용 `node.cmd`)는 `.node` 명령(`node run/tokens/ast <file>.node` 포함)과 `node server start/stop/status`만 `nodelang`으로 전달합니다. `node -v`, `node app.js`, `npm` 같은 나머지 명령은 기존 Node.js 실행 파일(`nvm`, `fnm`, `volta`, Homebrew 또는 시스템 Node)이 그대로 처리합니다.

## 에디터 확장 프로그램 (VS Code & Zed)

### VS Code / Antigravity / Cursor (`editors/vscode/` & `.vscode/`)
최신 설치 패키지: **`editors/vscode/dist/nodelang-0.4.0.vsix`**

```powershell
# 빌드 및 VS Code에 바로 설치
python editors/vscode/build_vsix.py --install
```

또는 VS Code에서 수동 설치: **Extensions** → **`...`** → **Install from VSIX...** → `editors/vscode/dist/nodelang-0.4.0.vsix` 선택.
*(선택 사항: 활성 아이콘 테마가 `.node` 로고를 덮어쓰는 경우 **"NodeLang Icons"** 파일 아이콘 테마를 활성화하세요.)*

이 워크스페이스에는 **`.vscode/`**(`settings.json`, `tasks.json`, `extensions.json`, `manifest.json`)도 포함되어 있어 `*.node` 파일이 자동으로 `nodelang`으로 인식되고, `export("...")` 문자열 내부의 시맨틱 하이라이팅과 자동 완성이 활성화되며, `Ctrl+Shift+B`를 눌러 열린 `.node` 파일을 즉시 실행할 수 있습니다.

### Zed (`editors/zed/`)
Zed는 **`extension.toml`** 매니페스트만 읽습니다(`.vscode/manifest.json` / `package.json` 제외). 완전한 Zed 확장은 **`editors/zed/`**에 제공됩니다(벡터 SVG `NodeLang Icons`, 구문 강조, `nodelang lsp`):

1. **Zed** 실행 → `Ctrl+Shift+P`(macOS: `Cmd+Shift+P`) → **`zed: install dev extension`** 선택.
2. **`editors/zed`** 폴더 선택(`.vscode`가 아님).
3. *(선택 사항)* Zed `settings.json`에 `"semantic_tokens": "combined"`를 추가하여 전체 LSP 시맨틱 색상을 활성화하고 **`NodeLang Icons (Dark)`** / **`NodeLang Icons (Light)`** 아이콘 테마를 선택하세요.

## 빠른 예제

```node
// Python 스타일 들여쓰기 파이프라인 (':' 뒤 탭 / 공백)
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")

cube(4):
    move(4, 4, 4)
    name("kubus")
    export("out/cube.obj")
```

## 핵심 문법

- **변수 / 객체**: `create x = 10` (또는 별칭 `let x = 10`), 재할당 `x = x + 5`
- **자료형**: 정수, 실수, 문자열(`"..."`), 불리언(`true`/`false`), `null`, 리스트(`[1, 2, 3]`), `Mesh`
- **주석**: `// 한 줄`, `# 한 줄`, `/* 블록 */`
- **들여쓰기 파이프라인**(권장): 줄 끝을 `:`로 닫고 다음 줄을 들여쓰기(탭/공백)합니다(`a:\n    f(b)\n    g(c)`는 `g(f(a, b), c)`와 동일)
- **한 줄 파이프라인**(선택 / 호환): `a -> f(b)` 또는 `a |> f(b)`
- **명명 인자**: `cylinder(radius: 0.5, height: 3)` 또는 `cylinder(radius = 0.5, height = 3)`
- **연산자**: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, `||`, `!` (`+`는 두 `Mesh` 또는 두 리스트를 병합할 수도 있음)
- **조건문과 반복문**: `if / else if / else`, `for i in 0..6 { ... }`, `for i in 0..=6 { ... }`
- **함수**: `fn name(a, b = 1.0) { return ... }`

## 표준 내장 함수

### 3D 기본 도형
| 함수 | 설명 |
| --- | --- |
| `cube(size)` / `cube(w, h, d)` / `cube(width:, height:, depth:)` | `(0, 0, 0)` 중심의 직육면체/정육면체 |
| `sphere(radius=1, segments=16, rings=12)` | UV 구 |
| `cylinder(radius=1, height=2, segments=24, radius_top=null)` | 원기둥 또는 원뿔대 |
| `cone(radius=1, height=2, segments=24)` | 원뿔 |
| `pyramid(base=1, height=1, sides=4)` | 각뿔(`sides=4`는 축 정렬 정사각형 밑면) |
| `plane(width=1, depth=1, subdivisions=1)` | `y = 0`에서 `+Y`를 향하는 XZ 평면 |

### 변환 및 씬
- `move(mesh, x=0, y=0, z=0)` (별칭 `translate`)
- `rotate(mesh, x=0, y=0, z=0)` (도 단위, 순서 `Rx → Ry → Rz`)
- `scale(mesh, x=1, y=null, z=null)` (단일 인자 = 균일 스케일; 음수 스케일은 법선을 바깥쪽으로 유지하기 위해 와인딩을 자동 반전)
- `name(mesh, label)` — 객체 이름 설정(`.obj`의 `o <label>`, USD/glTF의 prim 이름)
- `color(mesh, "#RRGGBB" | "yellow" | r, g, b)` — 색상/재질 적용(RGB `0..1` 또는 `0..255` 지원; `.glb`/`.gltf`, `.obj`+`.mtl`, `.ply`, `.usda`, `.x3d`, `.scad`에 자동 저장)
- `merge(...)` — 여러 `Mesh` 또는 `Mesh` 리스트 병합
- `group(label, ...)` — 병합 후 이름 지정
- `export(mesh, filename="output.obj", format=null)` — **13가지 네이티브 3D 형식**으로 자동 내보내기(`.obj`, `.glb`, `.gltf`, `.stl` 바이너리/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`)
- `load(filename)` — **7가지 네이티브 3D 형식**에서 메시 가져오기: **`.obj`**, **`.stl`**(바이너리/ASCII), **`.off`**, **`.ply`**, **`.glb`**, **`.gltf`**, **`.3mf`**
- `info(mesh)` — 객체 수, 정점 수, 면 수, 바운딩 박스 요약 출력

CLI로 형식 목록 확인:
```sh
nodelang formats
nodelang formats --check .glb
```

다중 형식 내보내기 및 가져오기 예제:
```node
create meja = load("models/meja.obj"):
    move(0, 0.5, 0)
    export("out/meja.glb")
    export("out/meja.stl", format: "stl_ascii")
    export("out/meja.3mf")
```

### 3D 템플릿 (`template`, `pub`, `import`)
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

### 복제 및 11가지 겹침 방지 영역
`clone(obj)`를 `count(n)` 및 `area(type, ...)`와 함께 사용하세요:
- `expand`(흙 블록처럼 겹치지 않고 퍼짐), `grid`, `line`, `stack`, `wall`, `circle`, `spiral`, `hex`, `scatter`, `terrain`, `cube_grid`.

### NodeLang 3D Studio (`http://localhost:6969`)
```sh
node server start     # 워크스페이스, 3D 파일, 코드 편집기 및 실시간 미리보기 열기
node server status
node server stop
```

### 수학 및 유틸리티
- 상수: `PI`, `pi`, `TAU`
- 수학 함수: `sin`, `cos`, `tan`, `sqrt`, `abs`, `min`, `max`, `floor`, `ceil`, `round`, `pow`, `rad`, `deg`
- 유틸리티: `print`, `str`, `int`, `float`, `len`, `push`, `range`

## Rust 포팅 계획 (`v1`)

| Python 모듈 (`v0.1`) | Rust 대응 모듈 (`v1`) |
| --- | --- |
| `nodelang/errors.py` | `src/error.rs` (`Span`, `NodeLangError`) |
| `nodelang/tokens.py` | `src/token.rs` (`enum TokenKind`, `struct Token`) |
| `nodelang/lexer.py` | `src/lexer.rs` |
| `nodelang/ast_nodes.py` | `src/ast.rs` (`enum Stmt`, `enum Expr`) |
| `nodelang/parser.py` | `src/parser.rs` |
| `nodelang/geometry.py` | `src/geometry.rs` (`struct Mesh`, `struct MeshPart`) |
| `nodelang/exporters.py` | `src/export.rs` (13 네이티브 3D 형식) |
| `nodelang/importers.py` | `src/import.rs` (7 네이티브 3D 형식) |
| `nodelang/cloner.py` | `src/cloner.rs` (11 겹침 없는 영역) |
| `nodelang/interpreter.py` | `src/eval.rs` & `src/builtins.rs` |
| `nodelang/lsp_server.py` | `src/lsp.rs` (LSP JSON-RPC 2.0) |
| `nodelang/server.py` | `src/server.rs` (NodeLang 3D Studio HTTP 서버) |
| `nodelang/repl.py` & `__main__.py` | `src/main.rs` (`clap` / `rustyline`) |
