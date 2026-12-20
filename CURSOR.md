# CURSOR.md

Read [AGENTS.md](./AGENTS.md) as the complete authoritative reference for **NodeLang (`.node`)**.

## Quick Cheat Sheet
- Declarations: `create x = expr` (preferred) or `let x = expr`.
- Indented pipeline (preferred):
  ```node
  create box = cube(2):
      move(0, 1, 0)
      color("#F5CD30")
      name("box")
      export("out/box.glb")
  ```
- Inline pipes also work: `a -> f(b)` or `a |> f(b)`.
- Functions/loops/conditionals use braces `{ ... }`: `fn`, `if`/`else if`/`else`, `for i in 0..6 { ... }`, `0..=6`.
- Built-ins: primitives (`cube`, `sphere`, `cylinder`, `cone`, `pyramid`, `plane`), transforms/scene (`move`, `translate`, `rotate`, `scale`, `name`, `color`, `merge`, `group`, `export`, `load`, `info`), math (`sin`, `cos`, `tan`, `sqrt`, `abs`, `min`, `max`, `floor`, `ceil`, `round`, `pow`, `rad`, `deg`, `PI`, `pi`, `TAU`), utils (`print`, `str`, `int`, `float`, `len`, `push`, `range`).
- **Avoid:** `def`, `class`, `import`, `while`, f-strings, and `mesh.move(...)` method calls.
- Run: `node file.node` (or `nodelang file.node`). Test: `python -m unittest discover -s tests -v`.
