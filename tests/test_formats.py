import base64
import io
import json
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from nodelang import run_source
from nodelang.errors import EvalError
from nodelang.exporters import EXPORT_FORMATS, export_mesh, supported_export_extensions
from nodelang.geometry import make_cube, make_pyramid, merge_meshes, rename_mesh, transform_move
from nodelang.importers import load_mesh


def _sample_scene():
    a = rename_mesh(make_cube(2, 2, 2), "box")
    # Deliberately duplicate part name to verify deduplication in USD/COLLADA/OpenSCAD
    b = rename_mesh(transform_move(make_cube(1, 1, 1), 4, 0, 0), "box")
    c = rename_mesh(transform_move(make_pyramid(2, 3, 4), -4, 0, 0), "roof")
    return merge_meshes([a, b, c])


class TestFormats(unittest.TestCase):
    def test_all_13_export_formats_and_roundtrips(self) -> None:
        scene = _sample_scene()
        # 2 cubes (12 tris each) + 1 pyramid (4 side tris + 2 base tris = 6 tris) = 30 tris
        expected_tris = 30

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. OBJ round-trip (multi-object)
            p, k = export_mesh(scene, root / "scene.obj")
            self.assertEqual(k, "obj")
            loaded_obj = load_mesh(p)
            self.assertEqual(loaded_obj.part_count, 3)
            self.assertEqual(loaded_obj.vertex_count, scene.vertex_count)
            self.assertEqual(loaded_obj.face_count, scene.face_count)

            # 2a. Binary STL + round-trip
            p, k = export_mesh(scene, root / "scene.stl")
            self.assertEqual(k, "stl")
            raw_stl = p.read_bytes()
            self.assertFalse(raw_stl.startswith(b"solid "))
            self.assertEqual(len(raw_stl), 84 + 50 * expected_tris)
            tri_count = struct.unpack_from("<I", raw_stl, 80)[0]
            self.assertEqual(tri_count, expected_tris)
            loaded_stl = load_mesh(p)
            self.assertEqual(loaded_stl.face_count, expected_tris)
            self.assertEqual(loaded_stl.vertex_count, scene.vertex_count)

            # 2b. ASCII STL + round-trip
            p, k = export_mesh(scene, root / "scene_ascii.stl", fmt="stl_ascii")
            self.assertEqual(k, "stl_ascii")
            text_stl = p.read_text(encoding="utf-8")
            self.assertTrue(text_stl.startswith("solid nodelang"))
            self.assertIn("endsolid nodelang", text_stl)
            loaded_stl_ascii = load_mesh(p)
            self.assertEqual(loaded_stl_ascii.face_count, expected_tris)

            # 3. PLY + round-trip
            p, k = export_mesh(scene, root / "scene.ply")
            self.assertEqual(k, "ply")
            ply_text = p.read_text(encoding="utf-8")
            self.assertIn(f"element vertex {scene.vertex_count}", ply_text)
            self.assertIn(f"element face {scene.face_count}", ply_text)
            loaded_ply = load_mesh(p)
            self.assertEqual(loaded_ply.vertex_count, scene.vertex_count)
            self.assertEqual(loaded_ply.face_count, scene.face_count)

            # 4. glTF 2.0 JSON (embedded base64 buffer + min/max)
            p, k = export_mesh(scene, root / "scene.gltf")
            self.assertEqual(k, "gltf")
            gltf = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(gltf["asset"]["version"], "2.0")
            self.assertEqual(len(gltf["meshes"]), 3)
            self.assertEqual(len(gltf["nodes"]), 3)
            uri = gltf["buffers"][0]["uri"]
            self.assertTrue(uri.startswith("data:application/octet-stream;base64,"))
            decoded = base64.b64decode(uri.split(",", 1)[1])
            self.assertEqual(len(decoded), gltf["buffers"][0]["byteLength"])
            first_pos = gltf["accessors"][0]
            self.assertEqual(first_pos["min"], [-1.0, -1.0, -1.0])
            self.assertEqual(first_pos["max"], [1.0, 1.0, 1.0])

            # 5. GLB 2.0 binary container
            p, k = export_mesh(scene, root / "scene.glb")
            self.assertEqual(k, "glb")
            glb = p.read_bytes()
            magic, version, total_len = struct.unpack_from("<4sII", glb, 0)
            self.assertEqual(magic, b"glTF")
            self.assertEqual(version, 2)
            self.assertEqual(total_len, len(glb))
            json_len, json_type = struct.unpack_from("<II", glb, 12)
            self.assertEqual(json_type, 0x4E4F534A)
            self.assertEqual(json_len % 4, 0)
            glb_json = json.loads(glb[20 : 20 + json_len].decode("utf-8").strip())
            self.assertEqual(len(glb_json["meshes"]), 3)
            bin_off = 20 + json_len
            bin_len, bin_type = struct.unpack_from("<II", glb, bin_off)
            self.assertEqual(bin_type, 0x004E4942)
            self.assertEqual(bin_len % 4, 0)

            # 6. 3MF ZIP/XML
            p, k = export_mesh(scene, root / "scene.3mf")
            self.assertEqual(k, "3mf")
            with zipfile.ZipFile(p, "r") as zf:
                self.assertIn("[Content_Types].xml", zf.namelist())
                self.assertIn("_rels/.rels", zf.namelist())
                model_xml = zf.read("3D/3dmodel.model").decode("utf-8")
            xml_root = ET.fromstring(model_xml)
            ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
            self.assertEqual(len(xml_root.findall(".//m:object", ns)), 3)
            self.assertEqual(len(xml_root.findall(".//m:triangle", ns)), expected_tris)

            # 7. COLLADA (.dae & .collada alias)
            for fname in ("scene.dae", "scene.collada"):
                p, k = export_mesh(scene, root / fname)
                self.assertEqual(k, "dae")
                dae_root = ET.fromstring(p.read_text(encoding="utf-8"))
                self.assertTrue(dae_root.tag.endswith("COLLADA"))

            # 8. USDA (.usda & .usd alias) with deduplicated prim names
            for fname in ("scene.usda", "scene.usd"):
                p, k = export_mesh(scene, root / fname)
                self.assertEqual(k, "usda")
                usda = p.read_text(encoding="utf-8")
                self.assertTrue(usda.startswith("#usda 1.0"))
                self.assertIn('def Mesh "box"', usda)
                self.assertIn('def Mesh "box_2"', usda)
                self.assertIn('def Mesh "roof"', usda)

            # 9. OFF + round-trip
            p, k = export_mesh(scene, root / "scene.off")
            self.assertEqual(k, "off")
            off_text = p.read_text(encoding="utf-8")
            self.assertTrue(off_text.startswith("OFF\n"))
            loaded_off = load_mesh(p)
            self.assertEqual(loaded_off.vertex_count, scene.vertex_count)
            self.assertEqual(loaded_off.face_count, scene.face_count)

            # 10. X3D XML
            p, k = export_mesh(scene, root / "scene.x3d")
            self.assertEqual(k, "x3d")
            x3d_root = ET.fromstring(p.read_text(encoding="utf-8"))
            self.assertEqual(x3d_root.tag, "X3D")
            self.assertEqual(len(x3d_root.findall(".//IndexedFaceSet")), 3)

            # 11. DXF ASCII
            p, k = export_mesh(scene, root / "scene.dxf")
            self.assertEqual(k, "dxf")
            dxf = p.read_text(encoding="utf-8")
            self.assertIn("ENTITIES", dxf)
            self.assertIn("3DFACE", dxf)
            self.assertTrue(dxf.strip().endswith("EOF"))

            # 12. OpenSCAD
            p, k = export_mesh(scene, root / "scene.scad")
            self.assertEqual(k, "scad")
            scad = p.read_text(encoding="utf-8")
            self.assertIn("polyhedron(", scad)
            self.assertIn("union() {", scad)
            self.assertIn("module box()", scad)
            self.assertIn("module box_2()", scad)

            # 13. XYZ & PTS point cloud
            for fname in ("scene.xyz", "scene.pts"):
                p, k = export_mesh(scene, root / fname)
                self.assertEqual(k, "xyz")
                xyz_lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
                self.assertEqual(len(xyz_lines), scene.vertex_count)

        self.assertGreaterEqual(len(EXPORT_FORMATS), 13)
        self.assertIn(".glb", supported_export_extensions())

    def test_nodelang_export_and_load_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = """
            create b = cube(2):
                name("b")
                export("out/b.glb")
                export("out/b.stl")
                export("out/b.3mf")
                export("out/b.dae")
                export("out/b.usda")
                export("out/b.obj")

            create reloaded = load("out/b.stl"):
                move(5, 0, 0)
                name("reloaded")

            reloaded
            """
            buf = io.StringIO()
            with redirect_stdout(buf):
                result, interp = run_source(src, base_dir=tmp_path)
            self.assertEqual(len(interp.exported_files), 6)
            self.assertEqual(result.parts[0].name, "reloaded")
            self.assertEqual(result.vertex_count, 8)
            self.assertEqual(result.bounds(), ((4.0, -1.0, -1.0), (6.0, 1.0, 1.0)))

    def test_unsupported_extension_raises_eval_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(EvalError) as ctx:
                run_source('cube(2):\n    export("out/bad.max")', base_dir=Path(tmp))
            self.assertIn("Unsupported export file extension", ctx.exception.message)
            self.assertIn(".glb", ctx.exception.message)

    def test_color_material_exports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = """
            create a = cube(2):
                color("#F5CD30")
                name("yellow_box")
            create b = cube(1):
                move(3, 0, 0)
                color("blue")
                name("blue_box")
            create c = cube(1):
                move(6, 0, 0)
                color(164, 189, 71)
                name("green_box")
            create d = cube(1):
                move(9, 0, 0)
                color(0.1, 0.2, 0.3)
                name("dark_box")
            merge(a, b, c, d):
                export("out/colored.glb")
                export("out/colored.gltf")
                export("out/colored.obj")
                export("out/colored.ply")
                export("out/colored.usda")
                export("out/colored.x3d")
                export("out/colored.scad")
            """
            buf = io.StringIO()
            with redirect_stdout(buf):
                run_source(src, base_dir=tmp_path)

            gltf = json.loads((tmp_path / "out/colored.gltf").read_text(encoding="utf-8"))
            self.assertEqual(len(gltf["materials"]), 4)
            self.assertEqual(gltf["meshes"][0]["primitives"][0]["material"], 0)
            base_color = gltf["materials"][0]["pbrMetallicRoughness"]["baseColorFactor"]
            self.assertGreater(base_color[0], 0.8)  # bright yellow red channel in linear space
            self.assertLess(base_color[2], 0.1)     # low blue channel

            glb = (tmp_path / "out/colored.glb").read_bytes()
            json_len, _ = struct.unpack_from("<II", glb, 12)
            glb_json = json.loads(glb[20 : 20 + json_len].decode("utf-8").strip())
            self.assertEqual(len(glb_json["materials"]), 4)

            obj = (tmp_path / "out/colored.obj").read_text(encoding="utf-8")
            mtl = (tmp_path / "out/colored.mtl").read_text(encoding="utf-8")
            self.assertIn("mtllib colored.mtl", obj)
            self.assertIn("usemtl mat_f5cd30", obj)
            self.assertIn("newmtl mat_f5cd30", mtl)
            self.assertIn("Kd ", mtl)

            ply = (tmp_path / "out/colored.ply").read_text(encoding="utf-8")
            self.assertIn("property uchar red", ply)
            self.assertIn("245 205 48", ply)

            usda = (tmp_path / "out/colored.usda").read_text(encoding="utf-8")
            self.assertIn("primvars:displayColor", usda)

            x3d = (tmp_path / "out/colored.x3d").read_text(encoding="utf-8")
            self.assertIn("diffuseColor=", x3d)

            scad = (tmp_path / "out/colored.scad").read_text(encoding="utf-8")
            self.assertIn("color([", scad)

    def test_roblox_char_end_to_end(self) -> None:
        from nodelang import run_file

        roblox_path = Path(__file__).resolve().parent.parent / "roblox_char.node"
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            buf = io.StringIO()
            with redirect_stdout(buf):
                mesh, interp = run_file(roblox_path, base_dir=tmp_path)

            mn, mx = mesh.bounds()
            self.assertAlmostEqual(mn[1], 0.0, places=3)
            self.assertAlmostEqual(mx[1], 5.2, places=3)
            self.assertGreaterEqual(mesh.part_count, 18)

            glb_path = tmp_path / "out/roblox_noob.glb"
            obj_path = tmp_path / "out/roblox_noob.obj"
            mtl_path = tmp_path / "out/roblox_noob.mtl"
            self.assertTrue(glb_path.is_file())
            self.assertTrue(obj_path.is_file())
            self.assertTrue(mtl_path.is_file())
            self.assertEqual(len(interp.exported_files), 2)

            glb = glb_path.read_bytes()
            json_len, _ = struct.unpack_from("<II", glb, 12)
            glb_json = json.loads(glb[20 : 20 + json_len].decode("utf-8").strip())
            self.assertEqual(len(glb_json["materials"]), 4)  # kulit, baju, celana, wajah


if __name__ == "__main__":
    unittest.main()
