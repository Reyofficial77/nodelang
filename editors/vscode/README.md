# NodeLang for VS Code / Antigravity / Cursor

Extension resmi untuk file `.node` (**NodeLang v0.1**):

- **Logo Bahasa Kustom** — ikon kubus isometrik 3D dengan node sudut (varian dark & light) yang tampil di Explorer dan tab editor, plus file icon theme opsional **"NodeLang Icons"**.
- **Syntax Highlighting** — komentar (`//`, `#`, `/* */`), string, angka, keyword, konstanta, primitif 3D, transformasi, math/utilitas, named arguments (`radius:`), dan operator pipeline (`->`, `|>`).
- **Smart Autocomplete**:
  - Setelah `->` atau `|>`, otomatis memprioritaskan fungsi pipeable (`move`, `rotate`, `scale`, `name`, `export`, `info`, `translate`) tanpa argumen pertama `mesh`.
  - Di dalam panggilan fungsi (mis. `cylinder(|)`), otomatis menyarankan named parameter (`radius:`, `height:`, `segments:`, `radius_top:`).
  - Memindai variabel (`let`, `for`) dan fungsi (`fn`) di file aktif secara otomatis.
- **Signature Help & Hover Docs** — dokumentasi parameter lengkap dan otomatis menggeser indeks parameter saat dipanggil lewat pipe (`cube(4) -> move(1, |)` menyorot `y`).
- **Snippets Cepat** — `cube`, `box`, `sphere`, `cylinder`, `cone`, `pyramid`, `plane`, `pmove`, `prot`, `pscale`, `pname`, `pexp`, `pipe`, `fn`, `for`, `fori`, `if`, `ife`, `scene`.
- **Quick Run** — tombol Play di kanan atas editor (`NodeLang: Run Current .node File`) untuk menjalankan file `.node` langsung di terminal terintegrasi.
