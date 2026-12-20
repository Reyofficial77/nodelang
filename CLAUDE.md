# CLAUDE.md

@AGENTS.md

## Claude Code Quick Checklist
- Write `.node` files using `create name = expr:` with indented pipeline steps (`move`, `rotate`, `scale`, `color`, `name`, `export`), **never** dot methods (`mesh.move`) or `def`.
- Use `{ ... }` braces for `fn`, `if`, `else`, and `for` blocks (only pipelines use `:` + indentation).
- Do not add external Python dependencies to `nodelang/`; keep built-ins synced across `nodelang/interpreter.py`, `nodelang/lsp_server.py`, and `editors/vscode/languageData.js`.
- Verify changes with `python -m unittest discover -s tests -v`.
