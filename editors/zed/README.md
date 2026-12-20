# NodeLang Extension for Zed

Extension resmi **NodeLang (`.node`)** untuk editor **Zed** (Windows, macOS, Linux):

- **Logo Bahasa Kustom (`NodeLang Icons`)** — ikon SVG vektor berdasarkan `logo/node-lang.png` (varian Dark & Light).
- **Syntax Highlighting** — komentar (`//`, `#`, `/* */`), string, angka, keyword (`create`, `let`, `fn`, `for`, `in`, `if`, `else`, `return`), primitif 3D, fungsi built-in, dan named arguments.
- **LSP (`nodelang lsp`)** — smart autocomplete (pipe `->`/`|>` dan blok indentasi `:`, ekstensi file di dalam `export("out/model.`, parameter bernama, simbol dokumen), hover docs, signature help, error diagnostics live, dan semantic tokens.

## Cara Pasang (Dev Extension)

1. Pastikan `nodelang` (atau `python3` / `python`) tersedia di `PATH`.
2. Buka **Zed**.
3. Tekan `Ctrl+Shift+P` (macOS: `Cmd+Shift+P`) → pilih **`zed: install dev extension`**.
4. Pilih folder:
   ```
   <repo>/editors/zed
   ```
5. *(Opsional, agar pewarnaan semantic tokens LSP tampil penuh)* Tambahkan ke `settings.json` Zed:
   ```json
   {
     "semantic_tokens": "combined"
   }
   ```
6. *(Opsional, untuk logo `.node` di panel file)* Pilih icon theme **`NodeLang Icons (Dark)`** atau **`NodeLang Icons (Light)`** melalui `icon theme selector: toggle`.
