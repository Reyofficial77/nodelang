"""Zero-dependency pure-Python PNG icon generator & .vsix packager for NodeLang."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape, quoteattr as xml_quoteattr

EXT_DIR = Path(__file__).resolve().parent
DIST_DIR = EXT_DIR / "dist"
REPO_LOGO = EXT_DIR.parent.parent / "logo" / "node-lang.png"
ICON_PNG = EXT_DIR / "icons" / "node-lang.png"
NODERUST_ASSETS_DIR = EXT_DIR.parent.parent.parent / "node-rust" / "assets"
NODERUST_ICON_SVG = EXT_DIR / "icons" / "node-rust.svg"
NODERUST_BANNER_PNG = EXT_DIR / "icons" / "node-rust-banner.png"

INCLUDE_FILES = [
    "package.json",
    "README.md",
    "CHANGELOG.md",
    "LICENSE.md",
    "language-configuration.json",
    "extension.js",
    "languageData.js",
    "syntaxes/nodelang.tmLanguage.json",
    "syntaxes/noderust.tmLanguage.json",
    "snippets/nodelang.code-snippets",
    "snippets/noderust.code-snippets",
    "icons/node-lang.png",
    "icons/node-rust.svg",
    "icons/node-rust-banner.png",
    "icons/nodelang-icon-theme.json",
]

_CONTENT_TYPES_XML = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension=".json" ContentType="application/json"/>
  <Default Extension=".js" ContentType="application/javascript"/>
  <Default Extension=".svg" ContentType="image/svg+xml"/>
  <Default Extension=".png" ContentType="image/png"/>
  <Default Extension=".md" ContentType="text/markdown"/>
  <Default Extension=".code-snippets" ContentType="application/json"/>
  <Default Extension=".vsixmanifest" ContentType="text/xml"/>
</Types>
"""


def _point_in_poly(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    px, py = poly[-1]
    for qx, qy in poly:
        if (qy > y) != (py > y):
            x_intersect = (px - qx) * (y - qy) / (py - qy) + qx
            if x < x_intersect:
                inside = not inside
        px, py = qx, qy
    return inside


def _dist_to_segment(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> float:
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0.0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _in_rounded_rect(x: float, y: float, size: float, pad: float, radius: float) -> bool:
    left = pad
    right = size - pad
    top = pad
    bottom = size - pad
    if x < left or x > right or y < top or y > bottom:
        return False
    cx = min(max(x, left + radius), right - radius)
    cy = min(max(y, top + radius), bottom - radius)
    return math.hypot(x - cx, y - cy) <= radius


def generate_icon_png(out_path: Path = ICON_PNG, size: int = 128) -> Path:
    """Render a crisp 128x128 RGBA PNG of the NodeLang 3D cube-node badge."""
    scale = size / 32.0
    v_top = (16 * scale, 4 * scale)
    v_tr = (27 * scale, 10.2 * scale)
    v_tl = (5 * scale, 10.2 * scale)
    v_mid = (16 * scale, 16.4 * scale)
    v_bot = (16 * scale, 28 * scale)
    v_bl = (5 * scale, 21.8 * scale)
    v_br = (27 * scale, 21.8 * scale)

    face_top = [v_top, v_tr, v_mid, v_tl]
    face_left = [v_tl, v_mid, v_bot, v_bl]
    face_right = [v_tr, v_mid, v_bot, v_br]

    edges = [
        (v_top, v_tr),
        (v_tr, v_br),
        (v_br, v_bot),
        (v_bot, v_bl),
        (v_bl, v_tl),
        (v_tl, v_top),
        (v_tl, v_mid),
        (v_tr, v_mid),
        (v_mid, v_bot),
    ]

    nodes = [
        (v_top, 2.2 * scale, (2, 132, 199)),
        (v_tr, 2.1 * scale, (2, 132, 199)),
        (v_tl, 2.1 * scale, (79, 70, 229)),
        (v_mid, 2.3 * scale, (67, 56, 202)),
        (v_bot, 2.1 * scale, (67, 56, 202)),
        (v_bl, 1.9 * scale, (79, 70, 229)),
        (v_br, 1.9 * scale, (2, 132, 199)),
    ]

    bg_color = (15, 23, 42, 255)      # #0F172A
    c_top = (56, 189, 248, 255)       # #38BDF8
    c_left = (99, 102, 241, 255)      # #6366F1
    c_right = (14, 165, 233, 255)     # #0EA5E9
    c_edge = (224, 242, 254, 255)     # #E0F2FE
    c_white = (248, 250, 252, 255)    # #F8FAFC
    edge_half = 0.58 * scale
    ring_w = 0.72 * scale
    badge_pad = 1.0 * scale
    badge_radius = 6.0 * scale

    # 2x2 supersampling for smooth edges
    samples = ((0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75))

    def sample(sx: float, sy: float) -> tuple[int, int, int, int]:
        if not _in_rounded_rect(sx, sy, size, badge_pad, badge_radius):
            return (0, 0, 0, 0)

        col = bg_color
        if _point_in_poly(sx, sy, face_top):
            col = c_top
        elif _point_in_poly(sx, sy, face_left):
            col = c_left
        elif _point_in_poly(sx, sy, face_right):
            col = c_right

        for a, b in edges:
            if _dist_to_segment(sx, sy, a[0], a[1], b[0], b[1]) <= edge_half:
                col = c_edge
                break

        for (nx, ny), r, ring_rgb in nodes:
            d = math.hypot(sx - nx, sy - ny)
            if d <= r - ring_w:
                col = c_white
                break
            if d <= r:
                col = (ring_rgb[0], ring_rgb[1], ring_rgb[2], 255)
                break

        return col

    rows = bytearray()
    for y in range(size):
        rows.append(0)  # PNG filter type 0 (None)
        for x in range(size):
            r_sum = g_sum = b_sum = a_sum = 0
            for ox, oy in samples:
                r, g, b, a = sample(x + ox, y + oy)
                r_sum += r * a
                g_sum += g * a
                b_sum += b * a
                a_sum += a
            if a_sum == 0:
                rows.extend((0, 0, 0, 0))
            else:
                alpha = a_sum // len(samples)
                rows.extend((
                    min(255, r_sum // a_sum),
                    min(255, g_sum // a_sum),
                    min(255, b_sum // a_sum),
                    min(255, alpha),
                ))

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(rows), level=9))
        + chunk(b"IEND", b"")
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(png_bytes)
    return out_path


def _vsix_manifest(pkg: dict) -> str:
    publisher = pkg["publisher"]
    name = pkg["name"]
    version = pkg["version"]
    display = pkg["displayName"]
    desc = pkg["description"]
    engine = pkg["engines"]["vscode"]
    categories = ",".join(pkg.get("categories", []))
    tags = ",".join(pkg.get("keywords", []))
    icon_rel = f"extension/{pkg['icon']}"
    repo = pkg.get("repository")
    repo_url = repo.get("url", "") if isinstance(repo, dict) else (repo or "")
    bugs = pkg.get("bugs")
    bugs_url = bugs.get("url", "") if isinstance(bugs, dict) else (bugs or "")
    banner = pkg.get("galleryBanner") if isinstance(pkg.get("galleryBanner"), dict) else {}
    banner_color = banner.get("color", "")
    banner_theme = banner.get("theme", "")

    extra_props = []
    if repo_url:
        extra_props.append(
            f'      <Property Id="Microsoft.VisualStudio.Services.Links.Source" Value={xml_quoteattr(repo_url)}/>'
        )
        extra_props.append(
            f'      <Property Id="Microsoft.VisualStudio.Services.Links.GitHub" Value={xml_quoteattr(repo_url)}/>'
        )
    if bugs_url:
        extra_props.append(
            f'      <Property Id="Microsoft.VisualStudio.Services.Links.Support" Value={xml_quoteattr(bugs_url)}/>'
        )
    if banner_color:
        extra_props.append(
            f'      <Property Id="Microsoft.VisualStudio.Services.Branding.Color" Value={xml_quoteattr(banner_color)}/>'
        )
    if banner_theme:
        extra_props.append(
            f'      <Property Id="Microsoft.VisualStudio.Services.Branding.Theme" Value={xml_quoteattr(banner_theme)}/>'
        )
    extra_props_xml = ("\n" + "\n".join(extra_props)) if extra_props else ""

    return f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">
  <Metadata>
    <Identity Language="en-US" Id={xml_quoteattr(name)} Version={xml_quoteattr(version)} Publisher={xml_quoteattr(publisher)}/>
    <DisplayName>{xml_escape(display)}</DisplayName>
    <Description xml:space="preserve">{xml_escape(desc)}</Description>
    <Categories>{xml_escape(categories)}</Categories>
    <Tags>{xml_escape(tags)}</Tags>
    <GalleryFlags>Public</GalleryFlags>
    <Properties>
      <Property Id="Microsoft.VisualStudio.Code.Engine" Value={xml_quoteattr(engine)}/>
      <Property Id="Microsoft.VisualStudio.Code.ExtensionDependencies" Value=""/>
      <Property Id="Microsoft.VisualStudio.Code.ExtensionPack" Value=""/>
      <Property Id="Microsoft.VisualStudio.Code.LocalizedLanguages" Value=""/>{extra_props_xml}
    </Properties>
    <Icon>{xml_escape(icon_rel)}</Icon>
  </Metadata>
  <Installation>
    <InstallationTarget Id="Microsoft.VisualStudio.Code"/>
  </Installation>
  <Dependencies/>
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true"/>
    <Asset Type="Microsoft.VisualStudio.Services.Content.Changelog" Path="extension/CHANGELOG.md" Addressable="true"/>
    <Asset Type="Microsoft.VisualStudio.Services.Content.License" Path="extension/LICENSE.md" Addressable="true"/>
    <Asset Type="Microsoft.VisualStudio.Services.Icons.Default" Path={xml_quoteattr(icon_rel)} Addressable="true"/>
  </Assets>
</PackageManifest>
"""


def sync_icon(out_path: Path = ICON_PNG) -> tuple[Path, str]:
    """Copy repo logo/node-lang.png (and sibling node-rust assets if present) into icons/."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if NODERUST_ASSETS_DIR.is_dir():
        nr_svg = NODERUST_ASSETS_DIR / "node-rust.svg"
        nr_banner = NODERUST_ASSETS_DIR / "node-rust-banner.png"
        if nr_svg.is_file():
            shutil.copyfile(nr_svg, NODERUST_ICON_SVG)
        if nr_banner.is_file():
            shutil.copyfile(nr_banner, NODERUST_BANNER_PNG)
    if REPO_LOGO.is_file():
        shutil.copyfile(REPO_LOGO, out_path)
        return out_path, f"copied from {REPO_LOGO}"
    generate_icon_png(out_path)
    return out_path, "generated fallback"


def build_vsix(output_path: Path | None = None) -> Path:
    """Package editors/vscode into a standards-compliant .vsix archive."""
    sync_icon(ICON_PNG)

    pkg = json.loads((EXT_DIR / "package.json").read_text(encoding="utf-8"))
    if output_path is None:
        DIST_DIR.mkdir(parents=True, exist_ok=True)
        output_path = DIST_DIR / f"{pkg['name']}-{pkg['version']}.vsix"
    else:
        output_path.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _CONTENT_TYPES_XML)
        zf.writestr("extension.vsixmanifest", _vsix_manifest(pkg))
        for rel in INCLUDE_FILES:
            src = EXT_DIR / rel
            if not src.is_file():
                raise FileNotFoundError(f"Missing extension file: {src}")
            zf.write(src, arcname=f"extension/{rel}")

    return output_path


def find_editor_cli(preferred: str | None = None) -> str | None:
    candidates = [preferred] if preferred else ["code", "code.cmd", "agy", "cursor", "cursor.cmd"]
    for name in candidates:
        if not name:
            continue
        found = shutil.which(name)
        if found:
            return found
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and optionally install the NodeLang VS Code extension (.vsix)")
    parser.add_argument("--output", type=Path, default=None, help="Output .vsix path")
    parser.add_argument("--install", action="store_true", help="Install the built .vsix into VS Code/Antigravity/Cursor")
    parser.add_argument("--editor", default=None, help="Editor CLI binary to use (e.g. code, agy, cursor)")
    parser.add_argument("--regen-icon", action="store_true", help="Regenerate icons/nodelang-icon.png before packaging")
    ns = parser.parse_args(argv)

    if ns.regen_icon:
        icon = generate_icon_png(ICON_PNG)
        print(f"Generated fallback icon: {icon}")
    else:
        icon, reason = sync_icon(ICON_PNG)
        print(f"Synced icon ({reason}): {icon}")

    vsix = build_vsix(ns.output)
    print(f"Built VSIX: {vsix}")

    if ns.install:
        cli = find_editor_cli(ns.editor)
        if not cli:
            print(
                "No editor CLI found (code/agy/cursor). Install manually in your editor:\n"
                f"  Extensions -> ... -> Install from VSIX... -> {vsix}",
                file=sys.stderr,
            )
            return 1
        print(f"Installing with: {cli} --install-extension {vsix} --force")
        proc = subprocess.run([cli, "--install-extension", str(vsix), "--force"], check=False)
        return proc.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
