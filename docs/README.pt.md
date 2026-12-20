<p align="center">
  <img src="../logo/node-banner.png" width="560" alt="NodeLang Banner">
</p>

# NodeLang (v0.1)

[English](../README.md) | [Bahasa Indonesia](README.id.md) | [Bahasa Melayu](README.ms.md) | [Tiếng Việt](README.vi.md) | [简体中文](README.zh.md) | [Filipino](README.fil.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Español](README.es.md) | **Português**

**NodeLang** é uma linguagem de programação para modelagem 3D procedural (`.node`) com suporte a **13 formatos nativos de exportação 3D** (`.obj`+`.mtl`, `.glb`, `.gltf`, `.stl` binário/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`) e **7 formatos nativos de importação** (`.obj`, `.stl`, `.off`, `.ply`, `.glb`, `.gltf`, `.3mf`). Ela inclui **Templates 3D** reutilizáveis (`template`/`pub`/`import`), **clonagem sem sobreposição** (`clone`/`count`/`area` com 11 tipos de layout) e o **NodeLang 3D Studio** (`http://localhost:6969`). A versão `v0.1` foi escrita em Python `3.10+` puro sem dependências externas e segue a arquitetura **Lexer → Parser → AST → Interpreter → Geometry Kernel → Exporters / Importers** para uma portabilidade limpa 1:1 para Rust na `v1`.

> Os arquivos de protótipo antigos (`node.py`, `cube.py`, `cube.obj`) permanecem inalterados.

## Instalação (Windows, macOS, Linux)

Certifique-se de que o **Python 3.10+** esteja instalado.

### Windows (PowerShell)
```powershell
.\install.ps1
# depois recarregue seu perfil (ou abra um novo terminal):
. $PROFILE
```

### macOS e Linux (`zsh` / `bash` / `fish`)
```sh
chmod +x install.sh
./install.sh
# depois recarregue o perfil do shell (conforme a saída do instalador), ex.:
source ~/.zshrc   # macOS (zsh padrão)
source ~/.bashrc  # Linux (bash padrão)
```

### Manual (todos os SOs)
```sh
python3 -m pip install -e .        # Windows: python -m pip install -e .
nodelang install-shell             # detecta o shell automaticamente e instala o smart wrapper
# ou escolha um shell específico:
nodelang install-shell --shell zsh # opções: bash, zsh, fish, powershell, pwsh
nodelang shell-hook bash           # apenas imprime o snippet sem gravar arquivos
nodelang uninstall-shell           # remove o wrapper com segurança
```

## Como usar

```sh
# Execute arquivos .node diretamente com o smart wrapper `node`
node examples/cube.node
node examples/house.node
node examples/temple.node
node examples/dirt_field.node

# Inicie o NodeLang 3D Studio (pré-visualização em tempo real e editor de código)
node server start

# Inspecione tokens e AST
node tokens examples/cube.node
node ast examples/cube.node

# Liste os formatos 3D suportados
nodelang formats
nodelang formats --check .glb

# Modo interativo (REPL)
nodelang repl
# ou simplesmente:
nodelang

# Alternativa explícita sem o wrapper
python -m nodelang examples/cube.node   # Linux/macOS: python3 -m nodelang ...

# Execute todos os testes unitários e de integração
python -m unittest discover -s tests -v # Linux/macOS: python3 -m unittest ...
```

> **Nota sobre Node.js:** O smart wrapper (`bash`, `zsh`, `fish`, PowerShell, `pwsh` e `node.cmd` para CMD na pasta do projeto) encaminha apenas comandos `.node` (incluindo `node run/tokens/ast <file>.node`) e `node server start/stop/status` para o `nodelang`. Todos os demais comandos como `node -v`, `node app.js` ou `npm` continuam sendo executados diretamente pelo executável Node.js (`nvm`, `fnm`, `volta`, Homebrew ou Node do sistema).

## Extensões de editor (VS Code e Zed)

### VS Code / Antigravity / Cursor (`editors/vscode/` e `.vscode/`)
Pacote pronto para instalação mais recente: **`editors/vscode/dist/nodelang-0.4.0.vsix`**

```powershell
# Compilar e instalar diretamente no VS Code
python editors/vscode/build_vsix.py --install
```

Ou instale manualmente no VS Code: **Extensions** → **`...`** → **Install from VSIX...** → selecione `editors/vscode/dist/nodelang-0.4.0.vsix`.
*(Opcional: ative o tema de ícones **"NodeLang Icons"** caso o tema atual substitua o logo `.node`.)*

Este workspace também inclui **`.vscode/`** (`settings.json`, `tasks.json`, `extensions.json`, `manifest.json`), fazendo com que arquivos `*.node` sejam reconhecidos automaticamente como `nodelang`, ativando destaque semântico e autocompletar dentro de strings `export("...")`, e permitindo executar o arquivo `.node` aberto pressionando `Ctrl+Shift+B`.

### Zed (`editors/zed/`)
O Zed lê apenas manifestos **`extension.toml`** (não `.vscode/manifest.json` / `package.json`). Uma extensão completa para o Zed está em **`editors/zed/`** (ícones vetoriais SVG `NodeLang Icons`, realce de sintaxe e `nodelang lsp`):

1. Abra o **Zed** → pressione `Ctrl+Shift+P` (macOS: `Cmd+Shift+P`) → selecione **`zed: install dev extension`**.
2. Escolha a pasta **`editors/zed`** (não `.vscode`).
3. *(Opcional)* Adicione `"semantic_tokens": "combined"` no `settings.json` do Zed para ativar completamente as cores semânticas do LSP e selecione **`NodeLang Icons (Dark)`** / **`NodeLang Icons (Light)`**.

## Exemplo rápido

```node
// Estilo de pipeline indentado parecido com Python (tab / espaços após ':')
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")

cube(4):
    move(4, 4, 4)
    name("kubus")
    export("out/cube.obj")
```

## Sintaxe principal

- **Variáveis / objetos**: `create x = 10` (ou alias `let x = 10`), reatribuição `x = x + 5`
- **Tipos de dados**: inteiro, ponto flutuante, string (`"..."`), booleano (`true`/`false`), `null`, lista (`[1, 2, 3]`) e `Mesh`
- **Comentários**: `// linha`, `# linha`, `/* bloco */`
- **Pipelines indentados** (recomendado): termine a linha com `:` e indente (tab/espaços) as etapas seguintes (`a:\n    f(b)\n    g(c)` equivale a `g(f(a, b), c)`)
- **Pipelines em uma linha** (opcional / compatibilidade): `a -> f(b)` ou `a |> f(b)`
- **Argumentos nomeados**: `cylinder(radius: 0.5, height: 3)` ou `cylinder(radius = 0.5, height = 3)`
- **Operadores**: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, `||`, `!` (`+` também combina dois `Mesh` ou duas listas)
- **Controle de fluxo e laços**: `if / else if / else`, `for i in 0..6 { ... }`, `for i in 0..=6 { ... }`
- **Funções**: `fn name(a, b = 1.0) { return ... }`

## Funções nativas padrão

### Primitivas 3D
| Função | Descrição |
| --- | --- |
| `cube(size)` / `cube(w, h, d)` / `cube(width:, height:, depth:)` | Caixa/cubo centralizado em `(0, 0, 0)` |
| `sphere(radius=1, segments=16, rings=12)` | Esfera UV |
| `cylinder(radius=1, height=2, segments=24, radius_top=null)` | Cilindro ou tronco de cone |
| `cone(radius=1, height=2, segments=24)` | Cone |
| `pyramid(base=1, height=1, sides=4)` | Pirâmide (`sides=4` cria base quadrada alinhada aos eixos) |
| `plane(width=1, depth=1, subdivisions=1)` | Plano XZ em `y = 0` voltado para `+Y` |

### Transformações e cena
- `move(mesh, x=0, y=0, z=0)` (alias `translate`)
- `rotate(mesh, x=0, y=0, z=0)` (em graus, ordem `Rx → Ry → Rz`)
- `scale(mesh, x=1, y=null, z=null)` (argumento único = uniforme; escala negativa inverte automaticamente o winding para manter as normais para fora)
- `name(mesh, label)` — define o nome do objeto (`o <label>` em `.obj`, nome do prim em USD/glTF)
- `color(mesh, "#RRGGBB" | "yellow" | r, g, b)` — aplica cor/material (suporta RGB `0..1` ou `0..255`; exportado automaticamente para `.glb`/`.gltf`, `.obj`+`.mtl`, `.ply`, `.usda`, `.x3d`, `.scad`)
- `merge(...)` — combina vários `Mesh` ou listas de `Mesh`
- `group(label, ...)` — combina e atribui um nome
- `export(mesh, filename="output.obj", format=null)` — exporta automaticamente para **13 formatos 3D nativos** (`.obj`, `.glb`, `.gltf`, `.stl` binário/ASCII, `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`)
- `load(filename)` — importa uma malha de **7 formatos 3D nativos**: **`.obj`**, **`.stl`** (binário/ASCII), **`.off`**, **`.ply`**, **`.glb`**, **`.gltf`** ou **`.3mf`**
- `info(mesh)` — exibe um resumo de objetos, vértices, faces e bounding box

Confira os formatos via CLI:
```sh
nodelang formats
nodelang formats --check .glb
```

Exemplo de exportação multiformato e importação:
```node
create meja = load("models/meja.obj"):
    move(0, 0.5, 0)
    export("out/meja.glb")
    export("out/meja.stl", format: "stl_ascii")
    export("out/meja.3mf")
```

### Templates 3D (`template`, `pub`, `import`)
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

### Clonagem e 11 tipos de área sem sobreposição
Use `clone(obj)` junto com `count(n)` e `area(type, ...)`:
- `expand` (espalha para fora como blocos de terra sem colisão), `grid`, `line`, `stack`, `wall`, `circle`, `spiral`, `hex`, `scatter`, `terrain`, `cube_grid`.

### NodeLang 3D Studio (`http://localhost:6969`)
```sh
node server start     # abra o workspace, arquivos 3D, editor de código e pré-visualização em tempo real
node server status
node server stop
```

### Matemática e utilitários
- Constantes: `PI`, `pi`, `TAU`
- Funções matemáticas: `sin`, `cos`, `tan`, `sqrt`, `abs`, `min`, `max`, `floor`, `ceil`, `round`, `pow`, `rad`, `deg`
- Utilitários: `print`, `str`, `int`, `float`, `len`, `push`, `range`

## Plano de portabilidade para Rust (`v1`)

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
| `nodelang/cloner.py` | `src/cloner.rs` (11 áreas sem sobreposição) |
| `nodelang/interpreter.py` | `src/eval.rs` e `src/builtins.rs` |
| `nodelang/lsp_server.py` | `src/lsp.rs` (LSP JSON-RPC 2.0) |
| `nodelang/server.py` | `src/server.rs` (servidor HTTP do NodeLang 3D Studio) |
| `nodelang/repl.py` e `__main__.py` | `src/main.rs` (`clap` / `rustyline`) |
