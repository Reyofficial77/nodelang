# NodeLang — Referensi Kode (`CODE.md`)

Panduan lengkap sintaks dan seluruh fungsi bawaan **NodeLang (`.node`)** beserta contoh penggunaannya.  
Sistem koordinat: **right-handed, Y-up**, winding sisi keluar **CCW**, dan nilai `Mesh` bersifat **immutable** (setiap transformasi menghasilkan `Mesh` baru).

---

## 1. Dasar Sintaks

| Fitur | Contoh | Penjelasan |
| :--- | :--- | :--- |
| Deklarasi variabel | `create x = 10` / `let x = 10` | `create` adalah gaya utama; `let` alias yang identik. |
| Ubah nilai variabel | `x = 20` | Variabel harus sudah dideklarasikan sebelumnya. |
| Pipeline indentasi (`:`) | lihat contoh di bawah | Gaya utama (mirip Python). Hasil ekspresi menjadi **argumen pertama** tiap baris di bawahnya. |
| Pipeline inline | `cube(2) -> move(0, 1, 0) \|> export("out/c.obj")` | Operator `->` dan `\|>` tetap didukung. |
| Fungsi | `fn buat_tiang(t = 4.0) { return cylinder(0.3, t) }` | Parameter dengan default harus diletakkan paling akhir. |
| Kondisi | `if a > 0 { ... } else if a == 0 { ... } else { ... }` | Wajib memakai kurung kurawal `{ ... }`. |
| Loop rentang | `for i in 0..5 { ... }` / `for i in 0..=5 { ... }` | `..` eksklusif (`0..4`), `..=` inklusif (`0..5`). |
| Loop list | `for item in items { ... }` | Iterasi setiap elemen di dalam list. |
| Named arguments | `cylinder(radius: 0.5, height: 3)` | Argumen posisi tidak boleh diletakkan setelah named argument. |
| List & indexing | `create warna = ["#FF0000", "#00FF00"]` / `warna[-1]` | Mendukung indeks negatif. |
| Komentar | `// baris`, `# baris`, `/* blok */` | Blok komentar mendukung nesting. |
| Operator | `+ - * / % == != < <= > >= && \|\| !` | `+` bekerja untuk angka, string, list, dan **`Mesh + Mesh`** (menggabungkan part). |

> **Yang tidak ada di NodeLang:** `def`, `class`, `struct`, `while`, `match`, `try`, f-string (`"id=" + str(i)` sebagai gantinya), dan method call (`mesh.move(...)` tidak valid — gunakan pipeline `:`, `->`, atau `move(mesh, ...)`).

```node
create lantai = plane(12, 12, subdivisions: 4):
    color("#4B8B3B")
    name("lantai")
```

---

## 2. 3D Primitives (Berpusat di `(0, 0, 0)`)

| Fungsi | Parameter | Penjelasan |
| :--- | :--- | :--- |
| `cube(...)` | `(size = 1.0)` atau `(width, height, depth)` | Membuat kubus/balok. Mendukung named `size:`, `width:`, `height:`, `depth:`. |
| `sphere(...)` | `(radius = 1.0, segments = 16, rings = 12)` | Membuat bola UV sphere. |
| `cylinder(...)` | `(radius = 1.0, height = 2.0, segments = 24, radius_top = null)` | Membuat tabung. `radius_top: 0` menghasilkan kerucut; `radius: 0` kerucut terbalik. |
| `cone(...)` | `(radius = 1.0, height = 2.0, segments = 24)` | Membuat kerucut menghadap `+Y`. |
| `pyramid(...)` | `(base = 1.0, height = 1.0, sides = 4)` | Membuat limas. `sides: 4` menghasilkan alas persegi sejajar sumbu. |
| `plane(...)` | `(width = 1.0, depth = 1.0, subdivisions = 1)` | Bidang datar XZ pada `y = 0` dengan normal `+Y`. |

```node
create kotak = cube(2, 1, 3)
create bola = sphere(radius: 1.2, segments: 24, rings: 16)
create tiang = cylinder(radius: 0.4, height: 5.0, segments: 24)
create atap = pyramid(base: 4.0, height: 2.0, sides: 4)
create tanah = plane(16, 16, subdivisions: 4)
```

---

## 3. Transformasi & Tampilan (Pipeable)

| Fungsi | Parameter | Penjelasan |
| :--- | :--- | :--- |
| `move` / `translate` | `(mesh, x = 0, y = 0, z = 0)` | Menggeser posisi objek. |
| `rotate` | `(mesh, x = 0, y = 0, z = 0)` | Memutar objek dalam **derajat** (urutan `Rx → Ry → Rz`). |
| `scale` | `(mesh, x = 1, y = null, z = null)` | 1 angka = seragam; skala negatif otomatis membalik winding agar normal tetap keluar. |
| `name` | `(mesh, label)` | Memberi nama objek (dipakai pada OBJ `o <label>`, USD, dan glTF). |
| `color` | `(mesh, "#RRGGBB" \| "#RGB" \| "nama" \| r, g, b)` | Warna hex, nama (`black`, `white`, `gray`, `grey`, `red`, `green`, `blue`, `yellow`, `orange`, `purple`, `cyan`, `brown`, `pink`), atau RGB `0..1` / `0..255`. |
| `material` | `(mesh, path, scale = 1.0, repeat_x = null, repeat_y = null)` | Menerapkan tekstur gambar (`.png`/`.jpg`) pada permukaan mesh dengan tiling UV. |

```node
create tembok = cube(4, 3, 0.5):
    material("textures/stone.png", repeat_x: 2, repeat_y: 1)
    move(0, 1.5, 0)
    rotate(0, 15, 0)
    name("tembok_batu")

create blok_emas = cube(1.5):
    color("#F5CD30")
    move(3, 0.75, 0)
    name("blok_emas")
```

---

## 4. Komposisi, Inspeksi & I/O

| Fungsi | Parameter | Penjelasan |
| :--- | :--- | :--- |
| `merge` | `(...items)` | Menggabungkan banyak `Mesh` (atau list berisi `Mesh`) menjadi satu scene. |
| `group` | `(label, ...items)` | Menggabungkan banyak `Mesh` lalu memberi nama grup `label`. |
| `info` | `(mesh)` | Mencetak jumlah objek, vertex, face, dan bounding box; mengembalikan `Mesh` (pipeable). |
| `load` | `(filename)` | Memuat model 3D dari `.obj`, `.stl`, `.off`, `.ply`, `.glb`, `.gltf`, atau `.3mf`. |
| `export` | `(target, filename = "output.obj", format = null)` | Mengekspor ke **13 format native** dan mengembalikan `Mesh`. |

Format ekspor native: `.obj` (+ `.mtl` otomatis bila berwarna/bermaterial), `.glb`, `.gltf`, `.stl` (binary default; `format: "stl_ascii"` untuk ASCII), `.ply`, `.3mf`, `.dae`/`.collada`, `.usda`/`.usd`, `.off`, `.x3d`, `.dxf`, `.scad`, `.xyz`/`.pts`.

```node
create objek = load("assets/prop.obj"):
    scale(0.5)
    move(0, 0.25, 0)

merge(objek, cube(1)):
    info()
    export("out/hasil.glb")
    export("out/hasil.obj")
```

---

## 5. Template & Modularitas

| Fungsi | Parameter | Penjelasan |
| :--- | :--- | :--- |
| `template` | `(...items)` atau `("nama", ...items)` | Mendaftarkan objek 3D sebagai template yang bisa diimpor file lain. |
| `pub` | `(True \| False)` atau piped `mesh: pub(True)` | Menandai file agar template di dalamnya boleh diimpor. |
| `import` | `(name, template_name = null)` | Memuat template publik dari folder skrip, `templates/`, atau `.nodelang/templates/`. Gagal jika tidak dipublikasikan atau terjadi circular import. |

**`templates/batu.node`:**
```node
create batu = cube(1):
    color("#7D8590")
    name("batu")
    template("batu")
    pub(True)
```

**`scene.node`:**
```node
create b = import("batu", "batu")
b:
    move(0, 0.5, 0)
    export("out/batu.glb")
```

---

## 6. Cloning Tanpa Tumpang Tindih (`clone` / `count` / `area`)

| Fungsi | Parameter | Penjelasan |
| :--- | :--- | :--- |
| `clone` | `(target, count = 1, area = expand, ...opts)` | Menduplikasi `Mesh`/template dengan jaminan **tanpa overlap AABB**. |
| `count` | `(mesh, n)` | Mengatur jumlah klon (urutan bebas dengan `area(...)`). |
| `area` | `(mesh, type, ...opts)` | Mengatur pola penyebaran klon (mendukung konstanta tanpa tanda kutip maupun string). |

### 11 Tipe Area

| Tipe Area | Pola Penyebaran |
| :--- | :--- |
| `expand` | Menyebar keluar mengisi bidang dari pusat (default). |
| `grid` | Baris × kolom teratur (`cols:`, `gap:`). |
| `line` | Berderet lurus sepanjang sumbu (`axis:`, `gap:`). |
| `stack` | Bertumpuk vertikal ke atas (`gap:`). |
| `wall` | Dinding bata/blok berlapis (`cols:`, `layers:`, `stagger:`). |
| `circle` | Melingkar mengelilingi titik pusat (`radius:`, `face_center:`). |
| `spiral` | Spiral keluar secara bertahap (`radius:`, `gap:`). |
| `hex` | Grid heksagonal rapat seperti sarang lebah (`gap:`). |
| `scatter` | Acak terdistribusi tanpa tabrakan (`radius:`, `seed:`). |
| `terrain` | Lahan bertingkat/bergelombang seperti blok tanah (`cols:`, `layers:`, `seed:`). |
| `cube_grid` | Kisi 3D penuh X-Y-Z (`cols:`, `layers:`, `gap:`). |

```node
create blok = cube(1):
    color("#8B5A2B")
    name("dirt")

clone(blok):
    count(16)
    area(terrain, cols: 4, gap: 0.05, seed: 42)
    export("out/terrain.glb")
```

---

## 7. Matematika, Konstanta & Utilitas

### Konstanta & Matematika
| Nama | Penjelasan |
| :--- | :--- |
| `PI`, `pi`, `TAU` | Konstanta π dan 2π. |
| `sin(x)`, `cos(x)`, `tan(x)` | Fungsi trigonometri (radian). |
| `rad(deg)`, `deg(rad)` | Konversi derajat ↔ radian. |
| `sqrt(x)`, `abs(x)`, `pow(base, exp)` | Akar kuadrat, nilai mutlak, pangkat. |
| `floor(x)`, `ceil(x)`, `round(x, digits = 0)` | Pembulatan bawah, atas, dan terdekat. |
| `min(...)`, `max(...)` | Nilai minimum / maksimum. |

### Utilitas
| Fungsi | Penjelasan |
| :--- | :--- |
| `print(...)` / `println(...)` | Mencetak teks/nilai ke console (mis. `println("Hello world")`). |
| `str(x)`, `int(x)`, `float(x)` | Konversi tipe data. |
| `len(x)` | Panjang list atau string. |
| `push(list, item)` | Menambahkan elemen ke list. |
| `range(start, end, step = 1)` | Membuat list angka berurutan. |

---

## 8. Contoh Lengkap

```node
create warna_pilar = "#E2E8F0"

fn buat_pilar(x, z, tinggi = 4.0) {
    create p = cylinder(radius: 0.35, height: tinggi, segments: 24):
        move(x, tinggi / 2.0, z)
        color(warna_pilar)
        name("pilar")
    return p
}

create alas = cube(8, 0.5, 8):
    move(0, 0.25, 0)
    color("#64748B")
    name("alas")

create pilar_list = [alas]
for i in 0..4 {
    create sudut = rad(i * 90 + 45)
    create px = cos(sudut) * 3.2
    create pz = sin(sudut) * 3.2
    push(pilar_list, buat_pilar(px, pz, 4.0))
}

merge(pilar_list):
    info()
    export("out/paviliun.glb")
    export("out/paviliun.obj")
```
