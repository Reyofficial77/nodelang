# NodeLang — Referensi Command (`COMMAND.md`)

Daftar lengkap perintah CLI **NodeLang** beserta penjelasan fungsinya.  
Setelah smart `node` wrapper terpasang (otomatis saat `npm install -g @nodelang/cli --foreground-scripts` atau `nodelang install-shell`), perintah `node *.node`, `node server ...`, `node src`, `node src-cli`, `node setup`, dan `node migrate rust` otomatis diarahkan ke `nodelang`, sedangkan command Node.js biasa (`node -v`, `node app.js`, `npm`) tetap berjalan normal.

---

## 1. Instalasi & Konfigurasi

| Command | Fungsi |
| :--- | :--- |
| `npm install -g @nodelang/cli --foreground-scripts` | Instalasi global via npm dengan wizard interaktif (port default `6969`, Enter = default, host, browser, workspace, shell hook). |
| `npm install -g @nodelang/cli` | Instalasi global silent memakai nilai default (`127.0.0.1:6969`). |
| `pkg install nodejs python && npm install -g @nodelang/cli --foreground-scripts` | Instalasi di **Termux (Android)**; otomatis menyesuaikan default browser & layout compact `node src-cli`. |
| `nodelang setup` / `node setup` | Menjalankan ulang wizard konfigurasi interaktif kapan saja; menyimpan ke `~/.nodelang/config.json` dan menyinkronkan `~/.nodelang/servers.json`. |
| `nodelang install-shell` | Mendeteksi shell otomatis (`bash`, `zsh`, `fish`, `powershell`, `pwsh`) dan memasang smart `node` wrapper. |
| `nodelang install-shell --shell <nama>` | Memasang smart wrapper khusus untuk shell tertentu. |
| `nodelang uninstall-shell` | Menghapus smart wrapper dari profil shell dengan aman. |
| `nodelang shell-hook <shell>` | Menampilkan snippet smart wrapper tanpa mengubah file profil. |

---

## 2. Menjalankan & Memeriksa Skrip `.node`

| Command | Fungsi |
| :--- | :--- |
| `node <file>.node` | Menjalankan file NodeLang (`.node`) langsung via smart wrapper. |
| `nodelang run <file>.node` | Menjalankan file `.node` tanpa bergantung pada smart wrapper. |
| `python -m nodelang <file>.node` | Menjalankan langsung lewat modul Python (`python3` di macOS/Linux). |
| `node tokens <file>.node` | Menampilkan daftar token hasil lexer beserta baris dan kolomnya. |
| `node ast <file>.node` | Menampilkan pohon sintaks abstrak (AST) hasil parser. |
| `nodelang repl` / `nodelang` | Membuka shell interaktif (REPL) untuk mencoba ekspresi NodeLang. |
| `nodelang formats` | Menampilkan semua 13 format ekspor dan 7 format impor native. |
| `nodelang formats --check .glb` | Mengecek apakah suatu ekstensi 3D didukung secara native. |

---

## 3. NodeLang 3D Studio Server (`localhost:6969`)

| Command | Fungsi |
| :--- | :--- |
| `node server start` | Menyalakan server **NodeLang 3D Studio** (editor + preview WebGL realtime) memakai host/port dari konfigurasi (default `http://127.0.0.1:6969`). |
| `node server start --port 8080` | Menyalakan Studio pada port khusus. |
| `node server start --host 0.0.0.0 --dir ./models --no-open` | Mengatur host, folder workspace awal, dan menonaktifkan auto-open browser. |
| `node server status` | Mengecek apakah server Studio sedang berjalan pada host/port aktif. |
| `node server restart` | Menghentikan server yang aktif lalu menjalankannya kembali. |
| `node server stop` | Menghentikan server Studio yang sedang berjalan. |

---

## 4. Server Resource Control (SRC)

| Command | Fungsi |
| :--- | :--- |
| `node src` | Membuka panel desktop **SRC** (GUI klasik bergaya XAMPP) untuk kelola server NodeLang, Node Rust, Node.js, Vite.js, dan command kustom. |
| `node src --config <servers.json>` | Membuka SRC GUI dengan file konfigurasi server tertentu. |
| `node src-cli` | Membuka **SRC versi CLI/TUI interaktif** — navigasi pakai **Arrow Keys** (`↑` `↓` `←` `→` / `Tab`), klik pakai **`Enter`**, shortcut `R` (Refresh), `A` (Add Server), `Q`/`Esc` (Quit). |
| `node src-cli --once` | Menampilkan 1 frame status SRC-CLI lalu langsung keluar (berguna untuk script/cek cepat). |
| `node src-cli --config <servers.json>` | Membuka SRC-CLI memakai file `servers.json` tertentu. |

---

## 5. Migrasi ke Node Rust (`.node` → `.nodest`)

| Command | Fungsi |
| :--- | :--- |
| `node migrate rust` | Mengompilasi seluruh file `.node` di folder aktif (rekursif) menjadi file `.nodest` v1 yang siap dipakai di **Node Rust**. |
| `node migrate rust examples` | Mengompilasi semua `.node` hanya di dalam folder `examples/`. |
| `node migrate rust examples/cube.node` | Mengompilasi satu file `.node` tertentu. |
| `node migrate rust examples --out migrated` | Menyimpan hasil `.nodest` ke folder tujuan `migrated/` sambil mempertahankan struktur subfolder. |

---

## 6. Utilitas Developer, LSP & Pengujian

| Command | Fungsi |
| :--- | :--- |
| `nodelang lsp` | Menjalankan Language Server Protocol (LSP) melalui stdio untuk integrasi editor. |
| `nodelang --version` / `-V` | Menampilkan versi NodeLang yang terpasang. |
| `nodelang --help` / `-h` | Menampilkan ringkasan bantuan CLI. |
| `python editors/vscode/build_vsix.py --install` | Membangun ulang dan memasang extension terpadu v1.0.0 ke VS Code / Antigravity / Cursor. |
| `python -m unittest discover -s tests -v` | Menjalankan seluruh unit & integration test suite (79 test). |
