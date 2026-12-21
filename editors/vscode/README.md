<p align="center">
  <img src="icons/node-rust-banner.png" alt="NodeLang &amp; Node Rust Banner" width="520" />
</p>

# NodeLang & Node Rust for VS Code / Antigravity / Cursor (v1.0.0)

Satu extension terpadu untuk seluruh ekosistem **NodeLang (`.node`)** dan **Node Rust / Node Script (`.ns`, `.nodest`)**:

## Bahasa & Ikon yang Didukung
- **NodeLang (`.node`)** — ikon `node-lang.png`, fokus pada pemodelan 3D prosedural dengan kode Python-style.
- **Node Rust / Node Script (`.ns`, `.nodest`)** — ikon `node-rust.svg`, fokus pada 3D modeling, rigging, animation/film, 3D game, dan sintaks `import <file> from <format> to <target.nodest>`.

## Fitur Utama
- **Syntax Highlighting & Semantic Tokens** — komentar (`//`, `#`, `/* */`), string, angka, keyword (`create`, `let`, `fn`, `import`/`from`/`to`, `on_start`, `on_update`), primitif (`cube`, `sphere`, `cylinder`, `cone`, `pyramid`, `plane`, `capsule`, `torus`), transformasi, rigging, animation/film, game world, dan operator pipeline (`:`, `->`, `|>`).
- **Smart Autocomplete, Hover Docs & Signature Help** — otomatis membedakan built-in `.node` (NodeLang) dan `.ns` (Node Rust), memprioritaskan fungsi pipeable di dalam blok `:` / `->` / `|>`, dan menyarankan named arguments.
- **Snippets Cepat** — untuk `.node` (`cube`, `box`, `pipe`, `scene`, dll.) dan `.ns` (`imp`, `rig`, `clip`, `film`, `world`, `game`, `capsule`, `torus`, `doc`).
- **Quick Run** — tombol Play di kanan atas editor:
  - `NodeLang: Run Current .node File` (`nodelang "<file>"`)
  - `Node Rust: Run Current .ns File` (`node-rust run "<file>"`)
