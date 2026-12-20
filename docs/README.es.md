<p align="center">
  <img src="../logo/node-banner.png" width="560" alt="NodeLang Banner">
</p>

# NodeLang (v0.1)

[English](../README.md) | [Bahasa Indonesia](README.id.md) | [Bahasa Melayu](README.ms.md) | [Tiếng Việt](README.vi.md) | [简体中文](README.zh.md) | [Filipino](README.fil.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | **Español** | [Português](README.pt.md)

**NodeLang** es un lenguaje de programación para modelado 3D procedural (`.node`) que admite **13 formatos nativos de exportación 3D** (`.obj`+`.mtl`, `.glb`, `.gltf`, `.stl` binario/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`) y **7 formatos nativos de importación** (`.obj`, `.stl`, `.off`, `.ply`, `.glb`, `.gltf`, `.3mf`). Incluye **Plantillas 3D** reutilizables (`template`/`pub`/`import`), **clonación sin solapamiento** (`clone`/`count`/`area` con 11 tipos de distribución) y **NodeLang 3D Studio** (`http://localhost:6969`). La versión `v0.1` está escrita en Python `3.10+` puro sin dependencias externas y sigue la arquitectura **Lexer → Parser → AST → Interpreter → Geometry Kernel → Exporters / Importers** para facilitar una portación 1:1 a Rust en `v1`.

> Los archivos de prototipo antiguos (`node.py`, `cube.py`, `cube.obj`) se mantienen sin cambios.

## Instalación (Windows, macOS, Linux)

Asegúrate de tener instalado **Python 3.10+**.

### Windows (PowerShell)
```powershell
.\install.ps1
# luego recarga tu perfil (o abre una terminal nueva):
. $PROFILE
```

### macOS y Linux (`zsh` / `bash` / `fish`)
```sh
chmod +x install.sh
./install.sh
# luego recarga el perfil de tu shell (según la salida del instalador), p. ej.:
source ~/.zshrc   # macOS (zsh por defecto)
source ~/.bashrc  # Linux (bash por defecto)
```

### Manual (todos los SO)
```sh
python3 -m pip install -e .        # Windows: python -m pip install -e .
nodelang install-shell             # autodetecta la shell e instala el smart wrapper
# o elige una shell específica:
nodelang install-shell --shell zsh # opciones: bash, zsh, fish, powershell, pwsh
nodelang shell-hook bash           # solo imprime el snippet sin escribir archivos
nodelang uninstall-shell           # elimina el wrapper de forma segura
```

## Uso

```sh
# Ejecuta archivos .node directamente con el smart wrapper `node`
node examples/cube.node
node examples/house.node
node examples/temple.node
node examples/dirt_field.node

# Inicia NodeLang 3D Studio (vista previa en tiempo real y editor de código)
node server start

# Inspecciona tokens y AST
node tokens examples/cube.node
node ast examples/cube.node

# Lista los formatos 3D compatibles
nodelang formats
nodelang formats --check .glb

# Modo interactivo (REPL)
nodelang repl
# o simplemente:
nodelang

# Alternativa explícita sin el wrapper
python -m nodelang examples/cube.node   # Linux/macOS: python3 -m nodelang ...

# Ejecuta todas las pruebas unitarias y de integración
python -m unittest discover -s tests -v # Linux/macOS: python3 -m unittest ...
```

> **Nota sobre Node.js:** El smart wrapper (`bash`, `zsh`, `fish`, PowerShell, `pwsh` y `node.cmd` para CMD en la carpeta del proyecto) solo reenvía comandos `.node` (incluidos `node run/tokens/ast <file>.node`) y `node server start/stop/status` a `nodelang`. Todos los demás comandos como `node -v`, `node app.js` o `npm` siguen ejecutándose directamente con tu ejecutable de Node.js (`nvm`, `fnm`, `volta`, Homebrew o Node del sistema).

## Extensiones de editor (VS Code y Zed)

### VS Code / Antigravity / Cursor (`editors/vscode/` y `.vscode/`)
Último paquete listo para instalar: **`editors/vscode/dist/nodelang-0.4.0.vsix`**

```powershell
# Compilar e instalar directamente en VS Code
python editors/vscode/build_vsix.py --install
```

O instala manualmente en VS Code: **Extensions** → **`...`** → **Install from VSIX...** → selecciona `editors/vscode/dist/nodelang-0.4.0.vsix`.
*(Opcional: activa el tema de iconos **"NodeLang Icons"** si tu tema actual reemplaza el logo `.node`.)*

Este espacio de trabajo también incluye **`.vscode/`** (`settings.json`, `tasks.json`, `extensions.json`, `manifest.json`) para que los archivos `*.node` se reconozcan automáticamente como `nodelang`, se active el resaltado semántico y autocompletado dentro de las cadenas `export("...")`, y puedas ejecutar el archivo `.node` abierto al instante pulsando `Ctrl+Shift+B`.

### Zed (`editors/zed/`)
Zed solo lee manifiestos **`extension.toml`** (no `.vscode/manifest.json` / `package.json`). Se incluye una extensión completa para Zed en **`editors/zed/`** (iconos SVG vectoriales `NodeLang Icons`, resaltado de sintaxis y `nodelang lsp`):

1. Abre **Zed** → pulsa `Ctrl+Shift+P` (macOS: `Cmd+Shift+P`) → selecciona **`zed: install dev extension`**.
2. Elige la carpeta **`editors/zed`** (no `.vscode`).
3. *(Opcional)* Agrega `"semantic_tokens": "combined"` en `settings.json` de Zed para habilitar por completo los colores semánticos de LSP, y elige **`NodeLang Icons (Dark)`** / **`NodeLang Icons (Light)`**.

## Ejemplo rápido

```node
// Estilo de pipeline indentado similar a Python (tab / espacios después de ':')
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")

cube(4):
    move(4, 4, 4)
    name("kubus")
    export("out/cube.obj")
```

## Sintaxis principal

- **Variables / objetos**: `create x = 10` (o alias `let x = 10`), reasignación `x = x + 5`
- **Tipos de datos**: entero, flotante, cadena (`"..."`), booleano (`true`/`false`), `null`, lista (`[1, 2, 3]`) y `Mesh`
- **Comentarios**: `// línea`, `# línea`, `/* bloque */`
- **Pipelines indentados** (recomendado): termina la línea con `:` e indenta (tab/espacios) los pasos siguientes (`a:\n    f(b)\n    g(c)` equivale a `g(f(a, b), c)`)
- **Pipelines en una línea** (opcional / compatibilidad): `a -> f(b)` o `a |> f(b)`
- **Argumentos con nombre**: `cylinder(radius: 0.5, height: 3)` o `cylinder(radius = 0.5, height = 3)`
- **Operadores**: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, `||`, `!` (`+` también combina dos `Mesh` o dos listas)
- **Control de flujo y bucles**: `if / else if / else`, `for i in 0..6 { ... }`, `for i in 0..=6 { ... }`
- **Funciones**: `fn name(a, b = 1.0) { return ... }`

## Funciones integradas estándar

### Primitivas 3D
| Función | Descripción |
| --- | --- |
| `cube(size)` / `cube(w, h, d)` / `cube(width:, height:, depth:)` | Caja/cubo centrado en `(0, 0, 0)` |
| `sphere(radius=1, segments=16, rings=12)` | Esfera UV |
| `cylinder(radius=1, height=2, segments=24, radius_top=null)` | Cilindro o tronco de cono |
| `cone(radius=1, height=2, segments=24)` | Cono |
| `pyramid(base=1, height=1, sides=4)` | Pirámide (`sides=4` crea una base cuadrada alineada a los ejes) |
| `plane(width=1, depth=1, subdivisions=1)` | Plano XZ en `y = 0` orientado hacia `+Y` |

### Transformaciones y escena
- `move(mesh, x=0, y=0, z=0)` (alias `translate`)
- `rotate(mesh, x=0, y=0, z=0)` (en grados, orden `Rx → Ry → Rz`)
- `scale(mesh, x=1, y=null, z=null)` (un solo argumento = uniforme; la escala negativa invierte el winding automáticamente para conservar las normales hacia afuera)
- `name(mesh, label)` — asigna nombre al objeto (`o <label>` en `.obj`, nombre de prim en USD/glTF)
- `color(mesh, "#RRGGBB" | "yellow" | r, g, b)` — aplica color/material (admite RGB `0..1` o `0..255`; se exporta automáticamente a `.glb`/`.gltf`, `.obj`+`.mtl`, `.ply`, `.usda`, `.x3d`, `.scad`)
- `merge(...)` — combina varios `Mesh` o listas de `Mesh`
- `group(label, ...)` — combina y asigna un nombre
- `export(mesh, filename="output.obj", format=null)` — exporta automáticamente a **13 formatos 3D nativos** (`.obj`, `.glb`, `.gltf`, `.stl` binario/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`)
- `load(filename)` — importa una malla desde **7 formatos 3D nativos**: **`.obj`**, **`.stl`** (binario/ASCII), **`.off`**, **`.ply`**, **`.glb`**, **`.gltf`** o **`.3mf`**
- `info(mesh)` — muestra un resumen de objetos, vértices, caras y caja delimitadora

Consulta los formatos por CLI:
```sh
nodelang formats
nodelang formats --check .glb
```

Ejemplo de exportación multiformato e importación:
```node
create meja = load("models/meja.obj"):
    move(0, 0.5, 0)
    export("out/meja.glb")
    export("out/meja.stl", format: "stl_ascii")
    export("out/meja.3mf")
```

### Plantillas 3D (`template`, `pub`, `import`)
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

### Clonación y 11 tipos de área sin solapamiento
Usa `clone(obj)` junto con `count(n)` y `area(type, ...)`:
- `expand` (se expande hacia afuera como bloques de tierra sin superponerse), `grid`, `line`, `stack`, `wall`, `circle`, `spiral`, `hex`, `scatter`, `terrain`, `cube_grid`.

### NodeLang 3D Studio (`http://localhost:6969`)
```sh
node server start     # abre workspace, archivos 3D, editor de código y vista previa en tiempo real
node server status
node server stop
```

### Matemáticas y utilidades
- Constantes: `PI`, `pi`, `TAU`
- Funciones matemáticas: `sin`, `cos`, `tan`, `sqrt`, `abs`, `min`, `max`, `floor`, `ceil`, `round`, `pow`, `rad`, `deg`
- Utilidades: `print`, `str`, `int`, `float`, `len`, `push`, `range`

## Plan de portación a Rust (`v1`)

| Módulo Python (`v0.1`) | Equivalente Rust (`v1`) |
| --- | --- |
| `nodelang/errors.py` | `src/error.rs` (`Span`, `NodeLangError`) |
| `nodelang/tokens.py` | `src/token.rs` (`enum TokenKind`, `struct Token`) |
| `nodelang/lexer.py` | `src/lexer.rs` |
| `nodelang/ast_nodes.py` | `src/ast.rs` (`enum Stmt`, `enum Expr`) |
| `nodelang/parser.py` | `src/parser.rs` |
| `nodelang/geometry.py` | `src/geometry.rs` (`struct Mesh`, `struct MeshPart`) |
| `nodelang/exporters.py` | `src/export.rs` (13 formatos 3D nativos) |
| `nodelang/importers.py` | `src/import.rs` (7 formatos 3D nativos) |
| `nodelang/cloner.py` | `src/cloner.rs` (11 áreas sin solapamiento) |
| `nodelang/interpreter.py` | `src/eval.rs` y `src/builtins.rs` |
| `nodelang/lsp_server.py` | `src/lsp.rs` (LSP JSON-RPC 2.0) |
| `nodelang/server.py` | `src/server.rs` (servidor HTTP de NodeLang 3D Studio) |
| `nodelang/repl.py` y `__main__.py` | `src/main.rs` (`clap` / `rustyline`) |
