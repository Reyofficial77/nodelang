import json
import struct
import tempfile
import unittest
from pathlib import Path

from nodelang import Interpreter, run_source
from nodelang.errors import EvalError
from nodelang.exporters import export_mesh, to_glb, to_gltf, to_x3d
from nodelang.server import mesh_to_viewer_json

REPO_ROOT = Path(__file__).resolve().parent.parent
STONE_PNG = REPO_ROOT / "examples" / "textures" / "stone.png"
WOOD_PNG = REPO_ROOT / "examples" / "textures" / "wood.png"


def _parse_glb_json(glb_bytes: bytes) -> dict:
    assert glb_bytes[:4] == b"glTF"
    version, total_len = struct.unpack("<II", glb_bytes[4:12])
    assert version == 2 and total_len == len(glb_bytes)
    json_len, json_type = struct.unpack("<II", glb_bytes[12:20])
    assert json_type == 0x4E4F534A
    return json.loads(glb_bytes[20 : 20 + json_len].decode("utf-8"))


class TestMaterial(unittest.TestCase):
    def test_sample_textures_exist(self) -> None:
        self.assertTrue(STONE_PNG.is_file())
        self.assertTrue(WOOD_PNG.is_file())
        self.assertEqual(STONE_PNG.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(WOOD_PNG.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_material_pipeline_scale_and_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = f'''
create blok = cube(2.0):
    material("{STONE_PNG.as_posix()}", scale: 2.0)
    move(1, 2, 3)
    rotate(0, 45, 0)
    scale(1.5)
    color("#FFFFFF")
    name("batu_besar")

clone(blok):
    count(4)
    area(expand)
'''
            mesh, _ = run_source(src, base_dir=Path(tmp))
            self.assertEqual(mesh.part_count, 4)
            for p in mesh.parts:
                self.assertEqual(Path(p.material), STONE_PNG.resolve())
                self.assertEqual(p.material_scale, (2.0, 2.0))
                self.assertIsNotNone(p.color)
                self.assertTrue(p.name.startswith("batu_besar"))

    def test_material_repeat_xy_and_direct_call(self) -> None:
        src = f'material(cube(2), "{WOOD_PNG.as_posix()}", repeat_x: 3, repeat_y: 1.5)'
        mesh, _ = run_source(src, base_dir=REPO_ROOT)
        self.assertEqual(mesh.parts[0].material_scale, (3.0, 1.5))
        self.assertEqual(Path(mesh.parts[0].material), WOOD_PNG.resolve())

    def test_material_errors(self) -> None:
        with self.assertRaises(EvalError):
            run_source('cube(1) -> material("does_not_exist.png")', base_dir=REPO_ROOT)
        with self.assertRaises(EvalError):
            run_source('cube(1) -> material("README.md")', base_dir=REPO_ROOT)
        with self.assertRaises(EvalError):
            run_source(f'cube(1) -> material("{STONE_PNG.as_posix()}", scale: 0)', base_dir=REPO_ROOT)

    def test_glb_gltf_embedded_texture_and_dedup(self) -> None:
        src = f'''
create b = cube(2):
    material("{STONE_PNG.as_posix()}", scale: 2.0)
clone(b):
    count(5)
    area(grid)
'''
        mesh, _ = run_source(src, base_dir=REPO_ROOT)

        glb_bytes = to_glb(mesh)
        glb_json = _parse_glb_json(glb_bytes)
        self.assertEqual(len(glb_json["images"]), 1, "cloned textured mesh must embed image once")
        self.assertEqual(len(glb_json["textures"]), 1)
        self.assertEqual(len(glb_json["samplers"]), 1)
        self.assertEqual(glb_json["images"][0]["mimeType"], "image/png")
        img_bv = glb_json["bufferViews"][glb_json["images"][0]["bufferView"]]
        self.assertNotIn("target", img_bv, "glTF image bufferView must omit target")
        for m in glb_json["meshes"]:
            prim = m["primitives"][0]
            self.assertIn("TEXCOORD_0", prim["attributes"])
            mat = glb_json["materials"][prim["material"]]
            self.assertIn("baseColorTexture", mat["pbrMetallicRoughness"])

        gltf_json = json.loads(to_gltf(mesh))
        self.assertTrue(gltf_json["buffers"][0]["uri"].startswith("data:application/octet-stream;base64,"))
        self.assertEqual(len(gltf_json["images"]), 1)

    def test_obj_mtl_and_x3d_exports_with_material(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_obj = Path(tmp) / "stone.obj"
            mesh, _ = run_source(f'cube(2) -> material("{STONE_PNG.as_posix()}")', base_dir=REPO_ROOT)
            saved, key = export_mesh(mesh, out_obj)
            self.assertEqual(key, "obj")
            obj_txt = saved.read_text(encoding="utf-8")
            mtl_txt = saved.with_suffix(".mtl").read_text(encoding="utf-8")
            self.assertIn("mtllib stone.mtl", obj_txt)
            self.assertIn("usemtl ", obj_txt)
            self.assertIn("vt ", obj_txt)
            self.assertIn("f 5/1 ", obj_txt)
            self.assertIn("map_Kd ", mtl_txt)
            self.assertIn("stone.png", mtl_txt)

            x3d_txt = to_x3d(mesh)
            self.assertIn("<ImageTexture ", x3d_txt)
            self.assertIn("stone.png", x3d_txt)

    def test_studio_viewer_json_includes_uvs_and_textures(self) -> None:
        src = f'''
create a = cube(2):
    material("{STONE_PNG.as_posix()}")
create b = cube(2):
    move(3, 0, 0)
    material("{STONE_PNG.as_posix()}")
merge(a, b)
'''
        mesh, _ = run_source(src, base_dir=REPO_ROOT)
        data = mesh_to_viewer_json(mesh)
        self.assertEqual(len(data["textures"]), 1)
        tid = next(iter(data["textures"].keys()))
        self.assertTrue(data["textures"][tid].startswith("data:image/png;base64,"))
        for p in data["parts"]:
            self.assertEqual(p["materialId"], tid)
            self.assertEqual(p["materialName"], "stone.png")
            self.assertEqual(p["color"], [1.0, 1.0, 1.0])
            self.assertEqual(len(p["uvs"]), (len(p["vertices"]) // 3) * 2)

    def test_textured_blocks_example_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ex_src = (REPO_ROOT / "examples" / "textured_blocks.node").read_text(encoding="utf-8")
            interp = Interpreter(base_dir=REPO_ROOT / "examples", save_exports=False)
            mesh, _ = run_source(ex_src, interpreter=interp)
            self.assertEqual(mesh.part_count, 3)
            self.assertEqual(Path(mesh.parts[0].material).name, "stone.png")
            self.assertEqual(Path(mesh.parts[1].material).name, "wood.png")
            self.assertIsNone(mesh.parts[2].material)
            glb = to_glb(mesh)
            meta = _parse_glb_json(glb)
            self.assertEqual(len(meta["images"]), 2)
            export_mesh(mesh, Path(tmp) / "blocks.obj")
            self.assertTrue((Path(tmp) / "blocks.mtl").is_file())


if __name__ == "__main__":
    unittest.main()
