import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from nodelang import AREA_TYPES, run_file, run_source
from nodelang.cloner import materialize_clones
from nodelang.errors import EvalError
from nodelang.exporters import export_mesh
from nodelang.geometry import Mesh, make_cube
from nodelang.importers import load_mesh

REPO_ROOT = Path(__file__).resolve().parent.parent


def _instance_boxes(mesh: Mesh) -> list[tuple[tuple[float, float, float], tuple[float, float, float]]]:
    """Compute per-part AABB bounding boxes for a single-part cloned mesh."""
    boxes = []
    for p in mesh.parts:
        xs = [v[0] for v in p.vertices]
        ys = [v[1] for v in p.vertices]
        zs = [v[2] for v in p.vertices]
        boxes.append(((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))))
    return boxes


def _boxes_overlap(a, b, tol: float = 1e-4) -> bool:
    (ax0, ay0, az0), (ax1, ay1, az1) = a
    (bx0, by0, bz0), (bx1, by1, bz1) = b
    ox = min(ax1, bx1) - max(ax0, bx0)
    oy = min(ay1, by1) - max(ay0, by0)
    oz = min(az1, bz1) - max(az0, bz0)
    return ox > tol and oy > tol and oz > tol


class TestTemplatesAndCloner(unittest.TestCase):
    def test_template_pub_and_import_success_and_named(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tpl_dir = root / "templates"
            tpl_dir.mkdir()
            (tpl_dir / "blocks.node").write_text(
                'pub(True)\n'
                'create a = cube(1):\n'
                '    color("#8B5A2B")\n'
                '    name("dirt")\n'
                'create b = cube(1, 0.5, 1):\n'
                '    color("#55AA44")\n'
                '    name("slab")\n'
                'template("slab", b)\n'
                'template(a)\n',
                encoding="utf-8",
            )
            src = (
                'create d = import("blocks")\n'
                'create s = import("blocks:slab")\n'
                '[d, s]\n'
            )
            res, _ = run_source(src, base_dir=root)
            self.assertEqual(res[0].parts[0].name, "dirt")
            self.assertEqual(res[1].parts[0].name, "slab")

    def test_import_private_or_unpublished_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "secret.node").write_text("create x = cube(1)\ntemplate(x)\n", encoding="utf-8")
            with self.assertRaises(EvalError) as ctx:
                run_source('import("secret")', base_dir=root)
            self.assertIn("pub(True)", ctx.exception.message)

            (root / "hidden.node").write_text("pub(False)\ncreate x = cube(1)\ntemplate(x)\n", encoding="utf-8")
            with self.assertRaises(EvalError):
                run_source('import("hidden")', base_dir=root)

    def test_circular_import_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.node").write_text('pub(True)\ncreate x = import("b")\ntemplate(x)\n', encoding="utf-8")
            (root / "b.node").write_text('pub(True)\ncreate y = import("a")\ntemplate(y)\n', encoding="utf-8")
            with self.assertRaises(EvalError) as ctx:
                run_file(root / "a.node", base_dir=root)
            self.assertIn("Circular import", ctx.exception.message)

    def test_all_11_area_types_have_zero_overlap(self) -> None:
        block = make_cube(1.0, 1.0, 1.0, name="dirt")
        for area in AREA_TYPES:
            with self.subTest(area=area):
                n = 12
                cloned = materialize_clones(block, n, area)
                self.assertEqual(cloned.part_count, n)
                boxes = _instance_boxes(cloned)
                for i in range(n):
                    for j in range(i + 1, n):
                        self.assertFalse(
                            _boxes_overlap(boxes[i], boxes[j]),
                            f"Area '{area}' had overlap between clone {i} {boxes[i]} and {j} {boxes[j]}",
                        )

    def test_clone_count_area_order_independent(self) -> None:
        src1 = """
        create b = cube(1)
        clone(b):
            count(9)
            area(grid, cols: 3, gap: 0.5)
        """
        src2 = """
        create b = cube(1)
        clone(b):
            area(grid, cols: 3, gap: 0.5)
            count(9)
        """
        r1, _ = run_source(src1)
        r2, _ = run_source(src2)
        self.assertEqual(r1.part_count, 9)
        self.assertEqual(r2.part_count, 9)
        self.assertEqual(r1.bounds(), r2.bounds())

    def test_glb_gltf_3mf_importers_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = 'create b = cube(2):\n    color("#F5CD30")\n    name("gold")\n'
            mesh, _ = run_source(src, base_dir=root)

            for ext in (".glb", ".gltf", ".3mf"):
                with self.subTest(ext=ext):
                    p, _ = export_mesh(mesh, root / f"test{ext}")
                    loaded = load_mesh(p)
                    self.assertEqual(loaded.part_count, 1)
                    self.assertEqual(loaded.face_count, 12)  # triangulated cube
                    if ext in (".glb", ".gltf"):
                        self.assertIsNotNone(loaded.parts[0].color)

    def test_dirt_field_example_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            buf = io.StringIO()
            with redirect_stdout(buf):
                mesh, interp = run_file(REPO_ROOT / "examples" / "dirt_field.node", base_dir=tmp_path)
            # 25 blocks * 2 parts (dirt + grass) = 50 parts
            self.assertEqual(mesh.part_count, 50)
            self.assertTrue((tmp_path / "out/dirt_field.glb").is_file())
            self.assertEqual(len(interp.exported_files), 1)


if __name__ == "__main__":
    unittest.main()
