# GitHub Copilot Instructions — NodeLang

Read `AGENTS.md` for the full NodeLang specification and repository architecture.

- NodeLang (`.node`) is a pure-Python 3.10+ stdlib 3D-modeling language (right-handed Y-up, outward CCW, immutable `Mesh`).
- Prefer `create name = expr:` with indented pipeline steps (`move`, `rotate`, `scale`, `color`, `name`, `export`, `info`). Inline `->` and `|>` are also valid.
- Use `{ ... }` braces for `fn`, `if`/`else`, and `for i in 0..n` (`0..=n` inclusive).
- Never generate `def`, `class`, `while`, `import`, f-strings, or dot method calls (`mesh.move(...)`).
- Use `color("#RRGGBB")`, `color("yellow")`, or `color(r, g, b)` (supports `0..1` and `0..255`).
- Export supports 13 native formats (`.obj`+`.mtl`, `.glb`, `.gltf`, `.stl` / `format: "stl_ascii"`, `.ply`, `.3mf`, `.dae`, `.usda`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`). Import via `load(...)` supports `.obj`, `.stl`, `.off`, `.ply`.
- Keep built-ins in sync across `nodelang/interpreter.py`, `nodelang/lsp_server.py`, and `editors/vscode/languageData.js`.
- Run `python -m unittest discover -s tests -v` after edits.
