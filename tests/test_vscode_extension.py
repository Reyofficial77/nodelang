import importlib.util
import json
import shutil
import struct
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from nodelang.interpreter import Interpreter

REPO_ROOT = Path(__file__).resolve().parent.parent
EXT_DIR = REPO_ROOT / "editors" / "vscode"


def _load_build_vsix():
    spec = importlib.util.spec_from_file_location("build_vsix", EXT_DIR / "build_vsix.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class TestVSCodeExtension(unittest.TestCase):
    def test_json_files_valid(self) -> None:
        json_files = [
            "package.json",
            "language-configuration.json",
            "syntaxes/nodelang.tmLanguage.json",
            "syntaxes/noderust.tmLanguage.json",
            "snippets/nodelang.code-snippets",
            "snippets/noderust.code-snippets",
            "icons/nodelang-icon-theme.json",
        ]
        for rel in json_files:
            with self.subTest(file=rel):
                data = json.loads((EXT_DIR / rel).read_text(encoding="utf-8"))
                self.assertIsInstance(data, dict)

    def test_custom_png_icon_synced_and_valid(self) -> None:
        build_mod = _load_build_vsix()
        repo_logo = REPO_ROOT / "logo" / "node-lang.png"
        self.assertTrue(repo_logo.is_file(), "Expected repo logo/node-lang.png to exist")

        with tempfile.TemporaryDirectory() as tmp:
            built_vsix = build_mod.build_vsix(Path(tmp) / "test.vsix")
            self.assertTrue(built_vsix.is_file())

        icon_path = EXT_DIR / "icons" / "node-lang.png"
        self.assertTrue(icon_path.is_file())
        raw = icon_path.read_bytes()
        self.assertEqual(raw, repo_logo.read_bytes(), "Extension icon must match logo/node-lang.png")
        self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(raw[12:16], b"IHDR")
        width, height = struct.unpack(">II", raw[16:24])
        self.assertGreater(width, 0)
        self.assertGreater(height, 0)

        pkg = json.loads((EXT_DIR / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(pkg["version"], "1.0.0")
        self.assertEqual(pkg["license"], "MIT")
        self.assertEqual(pkg["icon"], "icons/node-lang.png")
        vscodeignore = EXT_DIR / ".vscodeignore"
        self.assertTrue(vscodeignore.is_file())
        ignore_text = vscodeignore.read_text(encoding="utf-8")
        self.assertIn("build_vsix.py", ignore_text)
        self.assertIn("dist/**", ignore_text)
        self.assertEqual(pkg["contributes"]["languages"][0]["icon"]["dark"], "./icons/node-lang.png")
        self.assertEqual(pkg["contributes"]["languages"][0]["icon"]["light"], "./icons/node-lang.png")
        nr_lang = [l for l in pkg["contributes"]["languages"] if l["id"] == "noderust"][0]
        self.assertEqual(nr_lang["icon"]["dark"], "./icons/node-rust.svg")
        self.assertEqual(nr_lang["icon"]["light"], "./icons/node-rust.svg")
        self.assertIn(".ns", nr_lang["extensions"])
        self.assertIn(".nodest", nr_lang["extensions"])

        theme = json.loads((EXT_DIR / "icons" / "nodelang-icon-theme.json").read_text(encoding="utf-8"))
        self.assertEqual(theme["iconDefinitions"]["_nodelang"]["iconPath"], "./node-lang.png")
        self.assertEqual(theme["iconDefinitions"]["_noderust"]["iconPath"], "./node-rust.svg")
        self.assertEqual(theme["fileExtensions"]["ns"], "_noderust")
        self.assertEqual(theme["fileExtensions"]["nodest"], "_noderust")

    def test_language_data_and_builtins_sync(self) -> None:
        interp = Interpreter()
        expected_builtins = sorted(interp.globals.values.keys())

        script = r"""
const assert = require("assert");
const ld = require(process.argv[1]);

// Pipe context
assert.strictEqual(ld.isPipeContext("cube(4) -> "), true);
assert.strictEqual(ld.isPipeContext("  |> mo"), true);
assert.strictEqual(ld.isPipeContext("cube(4)"), false);
assert.strictEqual(ld.isPipeContext("let x = 1"), false);

// Export extension autocomplete context
assert.strictEqual(ld.isExportStringContext('export("out/house.'), true);
assert.strictEqual(ld.isExportStringContext('export(mesh, "out/house.g'), true);
assert.strictEqual(ld.isExportStringContext('export("out/house.glb"'), false);
assert.strictEqual(ld.isExportStringContext('print("out/house.'), false);

// Indented ':' pipeline context (spaces and tabs)
assert.strictEqual(ld.isIndentedPipeContext('create tanah = plane(16, 16, subdivisions: 4):\n    '), true);
assert.strictEqual(ld.isIndentedPipeContext('create tanah = plane(16, 16, subdivisions: 4):\n\tna'), true);
assert.strictEqual(ld.isIndentedPipeContext('create tanah = plane(16, 16, subdivisions: 4):\n    name("tanah")\n    '), true);
assert.strictEqual(ld.isIndentedPipeContext('create tanah = plane(16, 16, subdivisions: 4):\n'), false);
assert.strictEqual(ld.isIndentedPipeContext('create x = cube(2)\n    '), false);

// Enclosing call & piped parameter shift (both arrow and indented ':')
const pipedCall = ld.findEnclosingCall("cube(4) -> move(1, ");
assert.deepStrictEqual(pipedCall, { name: "move", argIndex: 1, isPiped: true });

const indentedCall = ld.findEnclosingCall('create x = cube(4):\n    move(1, ');
assert.deepStrictEqual(indentedCall, { name: "move", argIndex: 1, isPiped: true });

const normalCall = ld.findEnclosingCall("cylinder(radius: 1, ");
assert.deepStrictEqual(normalCall, { name: "cylinder", argIndex: 1, isPiped: false });

const nestedCall = ld.findEnclosingCall("move(cube(2), sin(rad(30)), ");
assert.deepStrictEqual(nestedCall, { name: "move", argIndex: 2, isPiped: false });

// Document symbols
const syms = ld.extractDocumentSymbols(`
// let ignored_comment = 1
create tanah = plane(16, 16, subdivisions: 4):
    name("tanah")
let wall = cube(4)
fn buat_pilar(tinggi = 5.0, radius = 0.45) {
  let inner = 1
  return cylinder(radius, tinggi)
}
for i in 0..6 {
  print("let ignored_string = 2")
}
`);
assert.deepStrictEqual(syms.vars, ["i", "inner", "tanah", "wall"]);
assert.strictEqual(syms.functions.length, 1);
assert.strictEqual(syms.functions[0].name, "buat_pilar");
assert.strictEqual(syms.functions[0].params.length, 2);
assert.strictEqual(syms.functions[0].params[0].default, "5.0");

// Every interpreter builtin must exist in languageData.js
const expected = JSON.parse(process.argv[2]);
const missing = expected.filter((name) => !ld.BUILTIN_MAP.has(name));
assert.deepStrictEqual(missing, [], "Missing builtins in languageData.js: " + missing.join(", "));
// Node Rust rigging/animation/film/game builtins must also be present
for (const sym of ["capsule", "torus", "rig", "add_bone", "bind_rig", "deform", "clip", "keyframe", "film", "add_shot", "world", "spawn", "simulate", "document"]) {
  assert.strictEqual(ld.NODERUST_BUILTIN_MAP.has(sym), true, "Missing Node Rust builtin: " + sym);
}
console.log("OK");
"""
        node_bin = shutil.which("node.exe") or shutil.which("node") or "node"
        proc = subprocess.run(
            [
                node_bin,
                "-e",
                script,
                str(EXT_DIR / "languageData.js"),
                json.dumps(expected_builtins),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"STDOUT: {proc.stdout}\nSTDERR: {proc.stderr}")
        self.assertEqual(proc.stdout.strip(), "OK")

    def test_vsix_packaging(self) -> None:
        build_mod = _load_build_vsix()
        with tempfile.TemporaryDirectory() as tmp:
            out_vsix = Path(tmp) / "nodelang-0.1.0.vsix"
            built = build_mod.build_vsix(out_vsix)
            self.assertTrue(built.is_file())
            with zipfile.ZipFile(built, "r") as zf:
                names = set(zf.namelist())
                required = {
                    "[Content_Types].xml",
                    "extension.vsixmanifest",
                    "extension/package.json",
                    "extension/LICENSE.md",
                    "extension/CHANGELOG.md",
                    "extension/extension.js",
                    "extension/languageData.js",
                    "extension/icons/node-lang.png",
                    "extension/icons/node-rust.svg",
                    "extension/icons/node-rust-banner.png",
                    "extension/icons/nodelang-icon-theme.json",
                    "extension/syntaxes/nodelang.tmLanguage.json",
                    "extension/syntaxes/noderust.tmLanguage.json",
                    "extension/snippets/nodelang.code-snippets",
                    "extension/snippets/noderust.code-snippets",
                }
                self.assertTrue(required.issubset(names), msg=f"Missing: {required - names}")
                manifest_xml = zf.read("extension.vsixmanifest")
                ET.fromstring(manifest_xml)


if __name__ == "__main__":
    unittest.main()
