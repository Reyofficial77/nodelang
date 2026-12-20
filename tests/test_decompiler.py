import base64
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from nodelang import Interpreter, run_source
from nodelang.decompiler import decompile_mesh_to_nodelang
from nodelang.exporters import export_mesh, to_glb
from nodelang.geometry import (
    Mesh,
    MeshPart,
    make_cone,
    make_cube,
    make_cylinder,
    make_plane,
    make_pyramid,
    make_sphere,
    rename_mesh,
    transform_move,
)
from nodelang.importers import load_mesh
from nodelang.server import create_server

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestDecompilerAndStudio(unittest.TestCase):
    def test_primitive_recognition_and_roundtrip(self) -> None:
        cases = [
            ("cube", transform_move(rename_mesh(make_cube(2.0, 3.0, 4.0), "balok"), 1, 2, -1)),
            ("plane", transform_move(rename_mesh(make_plane(10.0, 8.0), "lantai"), 0, 0.5, 0)),
            ("sphere", transform_move(rename_mesh(make_sphere(1.5, 16, 12), "bola"), 2, 1.5, 0)),
            ("cylinder", transform_move(rename_mesh(make_cylinder(1.0, 4.0, 20), "tiang"), -2, 2, 0)),
            ("cone", transform_move(rename_mesh(make_cone(1.2, 3.0, 16), "kerucut"), 0, 1.5, 2)),
            ("pyramid", transform_move(rename_mesh(make_pyramid(3.0, 2.5, 4), "atap"), 0, 3.0, 0)),
        ]
        for expected_kind, mesh in cases:
            with self.subTest(kind=expected_kind):
                code, summary = decompile_mesh_to_nodelang(mesh, source_label=f"{expected_kind}.obj")
                self.assertEqual(summary["primitivesDetected"], 1)
                self.assertEqual(summary["fallbackLoaded"], 0)
                self.assertEqual(summary["kinds"], [expected_kind])
                self.assertIn(f"{expected_kind}(", code)

                rebuilt, _ = run_source(code)
                self.assertEqual(rebuilt.part_count, 1)
                orig_sz = mesh.size()
                new_sz = rebuilt.size()
                for a, b in zip(orig_sz, new_sz):
                    self.assertAlmostEqual(a, b, places=1)

    def test_complex_mesh_fallback_load_wrapper(self) -> None:
        # Irregular tilted tetrahedron-like prism with uneven offsets
        verts = (
            (0.0, 0.0, 0.0),
            (2.3, 0.4, 0.1),
            (0.7, 0.2, 2.8),
            (1.1, 3.2, 0.9),
            (0.3, 1.7, 1.4),
        )
        faces = ((0, 2, 1), (0, 1, 3), (1, 2, 4), (2, 0, 3), (1, 4, 3), (2, 3, 4))
        mesh = Mesh((MeshPart(name="sculpt", vertices=verts, faces=faces, color=(0.5, 0.6, 0.7)),))
        code, summary = decompile_mesh_to_nodelang(
            mesh,
            source_label="sculpt.obj",
            source_rel_path="imported/sculpt.obj",
        )
        self.assertTrue(summary["needsSourceFile"])
        self.assertEqual(summary["fallbackLoaded"], 1)
        self.assertIn('load("imported/sculpt.obj")', code)
        self.assertIn('color("#8099B2")', code)

    def test_house_example_obj_decompile_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            house_src = (REPO_ROOT / "examples" / "house.node").read_text(encoding="utf-8")
            interp = Interpreter(base_dir=Path(tmp), save_exports=False)
            orig, _ = run_source(house_src, interpreter=interp)
            out_obj = Path(tmp) / "house.obj"
            export_mesh(orig, out_obj)
            loaded = load_mesh(out_obj)
            code, summary = decompile_mesh_to_nodelang(loaded, source_label="house.obj", source_rel_path="house.obj")
            self.assertGreater(summary["parts"], 0)
            rebuilt, _ = run_source(code, base_dir=Path(tmp))
            self.assertEqual(rebuilt.part_count, loaded.part_count)

    def test_studio_compile_3d_endpoint_and_ui_fixes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            cube_obj = ws / "demo_cube.obj"
            export_mesh(rename_mesh(make_cube(2.0, 2.0, 2.0), "kotak"), cube_obj)

            srv = create_server(ws, host="127.0.0.1", port=0)
            port = srv.server_address[1]
            base = f"http://127.0.0.1:{port}"
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                def post_json(path: str, payload: dict) -> dict:
                    req = urllib.request.Request(
                        f"{base}{path}",
                        data=json.dumps(payload).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        return json.loads(resp.read().decode("utf-8"))

                # 1. Compile existing workspace model
                res_ws = post_json("/api/compile-3d", {"modelPath": "demo_cube.obj"})
                self.assertTrue(res_ws["ok"])
                self.assertEqual(res_ws["suggestedName"], "demo_cube.node")
                self.assertIn("cube(2)", res_ws["code"])
                run_ws = post_json("/api/run", {"content": res_ws["code"]})
                self.assertTrue(run_ws["ok"])
                self.assertEqual(run_ws["mesh"]["stats"]["parts"], 1)

                # 2. Compile uploaded GLB (base64)
                glb_bytes = to_glb(rename_mesh(make_cylinder(1.0, 3.0, 16), "pilar"))
                res_up = post_json("/api/compile-3d", {
                    "filename": "pilar.glb",
                    "dataBase64": base64.b64encode(glb_bytes).decode("ascii"),
                })
                self.assertTrue(res_up["ok"])
                self.assertIn("cylinder(", res_up["code"])
                run_up = post_json("/api/run", {"content": res_up["code"]})
                self.assertTrue(run_up["ok"])
                self.assertEqual(run_up["mesh"]["stats"]["parts"], 1)

                # 3. Verify CSS fixes Viewer collapse bug (no 0px column trap)
                with urllib.request.urlopen(f"{base}/assets/style.css", timeout=5) as resp:
                    css = resp.read().decode("utf-8")
                self.assertNotIn("230px 0px 1fr", css)
                self.assertNotIn("230px 1fr 0px", css)
                self.assertIn("grid-template-columns: 230px minmax(0, 1fr);", css)

                # 4. Verify HTML/JS have blank initial editor & import buttons
                with urllib.request.urlopen(f"{base}/", timeout=5) as resp:
                    html = resp.read().decode("utf-8")
                self.assertIn('id="fileImportNode"', html)
                self.assertIn('id="fileImport3D"', html)
                with urllib.request.urlopen(f"{base}/assets/app.js", timeout=5) as resp:
                    js = resp.read().decode("utf-8")
                self.assertIn('el("codeEditor").value = "";', js)
                self.assertIn('"/api/compile-3d"', js)

                # 5. Path traversal still blocked
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    post_json("/api/compile-3d", {"modelPath": "../../secret.obj"})
                self.assertEqual(ctx.exception.code, 403)
            finally:
                srv.shutdown()
                srv.server_close()
                t.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
