import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from nodelang.__main__ import main as cli_main
from nodelang.migrate import compile_node_to_nodest, migrate_to_rust

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestMigrateRust(unittest.TestCase):
    def _validate_nodest_schema(self, path: Path) -> dict:
        raw = path.read_bytes()
        self.assertNotIn(b"\r", raw, f"{path} must use LF line endings")
        doc = json.loads(raw.decode("utf-8"))
        self.assertEqual(doc["format"], "nodest")
        self.assertEqual(doc["version"], 1)
        self.assertIn("meshes", doc)
        self.assertGreater(len(doc["meshes"]), 0)
        for part in doc["meshes"]:
            self.assertEqual(len(part["normals"]), len(part["vertices"]))
            self.assertEqual(len(part["uvs"]), len(part["vertices"]))
            self.assertEqual(part["skin"], [])
            self.assertEqual(len(part["material_scale"]), 2)
        self.assertEqual(doc["rigs"], [])
        self.assertEqual(doc["animations"], [])
        self.assertEqual(doc["films"], [])
        self.assertIsNone(doc["world"])
        return doc

    def test_compile_single_examples_to_nodest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_cube = Path(tmp) / "cube.nodest"
            saved_cube, mesh_cube = compile_node_to_nodest(REPO_ROOT / "examples" / "cube.node", out_cube)
            self.assertEqual(saved_cube, out_cube)
            self.assertIsNotNone(mesh_cube)
            doc_cube = self._validate_nodest_schema(out_cube)
            self.assertEqual(doc_cube["metadata"]["source_format"], "node")

            out_house = Path(tmp) / "house.nodest"
            saved_house, _ = compile_node_to_nodest(REPO_ROOT / "examples" / "house.node", out_house)
            self.assertEqual(saved_house, out_house)
            doc_house = self._validate_nodest_schema(out_house)
            self.assertGreaterEqual(len(doc_house["meshes"]), 2)

            out_roblox = Path(tmp) / "roblox_char.nodest"
            saved_roblox, _ = compile_node_to_nodest(REPO_ROOT / "roblox_char.node", out_roblox)
            self.assertEqual(saved_roblox, out_roblox)
            doc_roblox = self._validate_nodest_schema(out_roblox)
            self.assertTrue(any(p["color"] is not None for p in doc_roblox["meshes"]))

    def test_migrate_directory_and_cli_with_out_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src_dir = Path(tmp) / "proj"
            nested = src_dir / "models"
            out_dir = Path(tmp) / "migrated"
            nested.mkdir(parents=True)

            shutil.copyfile(REPO_ROOT / "examples" / "cube.node", src_dir / "cube.node")
            (nested / "pillar.node").write_text(
                'create p = cylinder(radius: 0.5, height: 3.0):\n'
                '    color("#8899AA")\n'
                '    name("pillar")\n',
                encoding="utf-8",
            )
            (src_dir / "helper_no_mesh.node").write_text('let x = 1 + 2\n', encoding="utf-8")

            summary = migrate_to_rust(src_dir, out_dir=out_dir)
            self.assertEqual(len(summary.compiled), 2)
            self.assertEqual(len(summary.skipped), 1)
            self.assertEqual(len(summary.failed), 0)
            self._validate_nodest_schema(out_dir / "cube.nodest")
            self._validate_nodest_schema(out_dir / "models" / "pillar.nodest")

            # Also verify CLI entrypoint
            out_cli = Path(tmp) / "cli_out"
            rc = cli_main(["migrate", "rust", str(src_dir), "--out", str(out_cli)])
            self.assertEqual(rc, 0)
            self._validate_nodest_schema(out_cli / "cube.nodest")

            # Cross-repo smoke check if node-rust binary exists locally
            for cand in (
                REPO_ROOT.parent / "node-rust" / "target" / "release" / "node-rust.exe",
                REPO_ROOT.parent / "node-rust" / "target" / "release" / "node-rust",
            ):
                if cand.is_file():
                    proc = subprocess.run(
                        [str(cand), "inspect", str(out_cli / "cube.nodest")],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
                    break


if __name__ == "__main__":
    unittest.main()
