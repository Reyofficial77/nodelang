# GEMINI.md

See [AGENTS.md](./AGENTS.md) for the complete **NodeLang (`.node`)** specification, built-in API, 3D formats, and maintainer rules.

## Essentials
- **Syntax:** `create x = expr:` with indented pipeline lines (spaces or tabs) or `->`/`|>`. `fn`, `if`/`else`, `for i in 0..n` (or `0..=n`) use `{ ... }`.
- **Do NOT use:** `def`, `class`, `while`, `import`, string interpolation, or `obj.method(...)`.
- **Coordinates:** right-handed Y-up, outward CCW winding, immutable `Mesh` values.
- **Built-ins:** `cube`, `sphere`, `cylinder`, `cone`, `pyramid`, `plane`, `move`/`translate`, `rotate`, `scale`, `name`, `color`, `merge`, `group`, `export` (13 native formats), `load` (`.obj`/`.stl`/`.off`/`.ply`/`.glb`/`.gltf`/`.3mf`), `info`, `template`, `pub(True|False)`, `import("...")`, `clone`, `count`, `area` (`expand`, `grid`, `line`, `stack`, `wall`, `circle`, `spiral`, `hex`, `scatter`, `terrain`, `cube_grid`), math, utils.
- **Studio:** `node server start` (`http://localhost:6969`).
- **Verify:** `node <file>.node` and `python -m unittest discover -s tests -v`.
