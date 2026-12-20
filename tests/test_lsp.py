import json
import subprocess
import sys
import tomllib
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from nodelang.interpreter import Interpreter
from nodelang.lsp_server import LanguageServer, _BUILTIN_MAP, _encode_semantic_tokens

REPO_ROOT = Path(__file__).resolve().parent.parent
VSCODE_DIR = REPO_ROOT / ".vscode"
ZED_DIR = REPO_ROOT / "editors" / "zed"


def _frame(msg: dict) -> bytes:
    body = json.dumps(msg).encode("utf-8")
    return f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body


def _parse_frames(raw: bytes) -> list[dict]:
    out = []
    pos = 0
    while pos < len(raw):
        sep = raw.find(b"\r\n\r\n", pos)
        if sep == -1:
            break
        headers = raw[pos:sep].decode("ascii")
        length = 0
        for line in headers.splitlines():
            if line.lower().startswith("content-length:"):
                length = int(line.split(":", 1)[1].strip())
        body_start = sep + 4
        body_end = body_start + length
        out.append(json.loads(raw[body_start:body_end].decode("utf-8")))
        pos = body_end
    return out


class TestLspAndWorkspace(unittest.TestCase):
    def test_lsp_builtins_synced_with_interpreter(self) -> None:
        interp = Interpreter()
        missing = sorted(set(interp.globals.values.keys()) - set(_BUILTIN_MAP.keys()))
        self.assertEqual(missing, [], f"Missing builtins in lsp_server.py: {missing}")

    def test_lsp_lifecycle_diagnostics_completion_hover_signature(self) -> None:
        ls = LanguageServer()

        init = ls.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        caps = init[0]["result"]["capabilities"]
        self.assertIn("completionProvider", caps)
        self.assertIn("semanticTokensProvider", caps)

        uri = "file:///demo.node"
        valid_src = (
            'create tanah = plane(16, 16, subdivisions: 4):\n'
            '    name("tanah")\n'
            '    color("#F5CD30")\n'
            '    export("out/demo.")\n'
            '    move(1, \n'
        )
        # Check valid doc diagnostics
        diags_ok = ls.handle_message({
            "jsonrpc": "2.0",
            "method": "textDocument/didOpen",
            "params": {"textDocument": {"uri": uri, "text": 'create x = cube(2):\n    color("yellow")\n'}},
        })
        self.assertEqual(diags_ok[0]["method"], "textDocument/publishDiagnostics")
        self.assertEqual(diags_ok[0]["params"]["diagnostics"], [])

        # Check invalid doc emits diagnostic
        diags_err = ls.handle_message({
            "jsonrpc": "2.0",
            "method": "textDocument/didChange",
            "params": {
                "textDocument": {"uri": uri, "version": 2},
                "contentChanges": [{"text": 'create x = cube(2):\nname("x")\n'}],
            },
        })
        self.assertEqual(len(diags_err[0]["params"]["diagnostics"]), 1)
        self.assertIn("indented pipeline step", diags_err[0]["params"]["diagnostics"][0]["message"])

        # Switch to completion/signature sample
        ls.documents[uri] = valid_src

        # Export string extension completion on line 3 (`    export("out/demo.")`)
        exp_comp = ls.handle_message({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "textDocument/completion",
            "params": {"textDocument": {"uri": uri}, "position": {"line": 3, "character": 21}},
        })[0]["result"]["items"]
        labels = {item["label"] for item in exp_comp}
        self.assertIn("glb", labels)
        self.assertIn("stl", labels)
        self.assertIn("3mf", labels)

        # Indented pipe completion right after `    `
        ls.documents[uri] = "create x = cube(2):\n    \n"
        pipe_comp = ls.handle_message({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "textDocument/completion",
            "params": {"textDocument": {"uri": uri}, "position": {"line": 1, "character": 4}},
        })[0]["result"]["items"]
        pipe_labels = {item["label"] for item in pipe_comp}
        self.assertIn("move", pipe_labels)
        self.assertIn("color", pipe_labels)
        self.assertIn("export", pipe_labels)

        # Signature help inside indented pipe shifts activeParameter (+1 for piped mesh)
        ls.documents[uri] = "create x = cube(2):\n    move(1, "
        sig = ls.handle_message({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "textDocument/signatureHelp",
            "params": {"textDocument": {"uri": uri}, "position": {"line": 1, "character": 12}},
        })[0]["result"]
        self.assertEqual(sig["activeParameter"], 2)  # mesh=0 (piped), x=1, y=2

        # Hover on builtin
        hov = ls.handle_message({
            "jsonrpc": "2.0",
            "id": 5,
            "method": "textDocument/hover",
            "params": {"textDocument": {"uri": uri}, "position": {"line": 1, "character": 5}},
        })[0]["result"]
        self.assertIn("move(mesh", hov["contents"]["value"])

        # Semantic tokens encoded in groups of 5
        tokens = _encode_semantic_tokens('create a = cube(2):\n    color("#F5CD30")\n')
        self.assertGreater(len(tokens), 0)
        self.assertEqual(len(tokens) % 5, 0)

    def test_lsp_stdio_subprocess(self) -> None:
        payload = (
            _frame({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
            + _frame({"jsonrpc": "2.0", "id": 2, "method": "shutdown", "params": None})
            + _frame({"jsonrpc": "2.0", "method": "exit"})
        )
        proc = subprocess.run(
            [sys.executable, "-m", "nodelang", "lsp"],
            input=payload,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr.decode("utf-8", errors="replace"))
        messages = _parse_frames(proc.stdout)
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["id"], 1)
        self.assertEqual(messages[0]["result"]["serverInfo"]["name"], "nodelang-lsp")
        self.assertEqual(messages[1]["id"], 2)

    def test_workspace_vscode_configs_valid(self) -> None:
        for name in ("settings.json", "tasks.json", "extensions.json", "manifest.json"):
            with self.subTest(file=name):
                path = VSCODE_DIR / name
                self.assertTrue(path.is_file(), f"Missing {path}")
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertIsInstance(data, dict)

        settings = json.loads((VSCODE_DIR / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings["files.associations"]["*.node"], "nodelang")

        exts = json.loads((VSCODE_DIR / "extensions.json").read_text(encoding="utf-8"))
        self.assertIn("nodelang.nodelang", exts["recommendations"])

        manifest = json.loads((VSCODE_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], "nodelang.nodelang")
        for section in ("icons", "vscode"):
            for key, rel in manifest[section].items():
                if key == "vsix":
                    # Built artifact inside gitignored dist/ — only check when present
                    continue
                target = (VSCODE_DIR / rel).resolve()
                self.assertTrue(target.is_file(), f"Manifest path {section}.{key} missing: {target}")

    def test_zed_extension_assets_valid(self) -> None:
        ext_toml = tomllib.loads((ZED_DIR / "extension.toml").read_text(encoding="utf-8"))
        self.assertEqual(ext_toml["id"], "nodelang")
        self.assertIn("nodelang-lsp", ext_toml["language_servers"])
        self.assertIn("rust", ext_toml["grammars"])

        cargo_toml = tomllib.loads((ZED_DIR / "Cargo.toml").read_text(encoding="utf-8"))
        self.assertEqual(cargo_toml["lib"]["crate-type"], ["cdylib"])

        lang_cfg = tomllib.loads((ZED_DIR / "languages" / "nodelang" / "config.toml").read_text(encoding="utf-8"))
        self.assertEqual(lang_cfg["name"], "NodeLang")
        self.assertIn("node", lang_cfg["path_suffixes"])

        self.assertTrue((ZED_DIR / "languages" / "nodelang" / "highlights.scm").is_file())
        self.assertTrue((ZED_DIR / "languages" / "nodelang" / "brackets.scm").is_file())

        icon_theme = json.loads((ZED_DIR / "icon_themes" / "nodelang-icons.json").read_text(encoding="utf-8"))
        self.assertEqual(len(icon_theme["themes"]), 2)
        for theme in icon_theme["themes"]:
            self.assertEqual(theme["file_suffixes"]["node"], "nodelang")

        for svg_file in (ZED_DIR / "icons").glob("*.svg"):
            root = ET.fromstring(svg_file.read_text(encoding="utf-8"))
            self.assertTrue(root.tag.endswith("svg"), msg=f"Invalid SVG: {svg_file}")


if __name__ == "__main__":
    unittest.main()
