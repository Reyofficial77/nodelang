import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from nodelang import run_file, run_source
from nodelang.errors import EvalError
from nodelang.geometry import Mesh

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestInterpreter(unittest.TestCase):
    def test_variables_functions_recursion_and_scoping(self) -> None:
        src = """
        let base = 10
        fn fact(n) {
          if n <= 1 {
            return 1
          }
          return n * fact(n - 1)
        }
        fn add_base(x, bonus = 2) {
          return x + base + bonus
        }
        let f = fact(5)
        let r = add_base(3)
        [f, r]
        """
        result, _ = run_source(src)
        self.assertEqual(result, [120, 15])

    def test_for_loops_ranges_and_lists(self) -> None:
        src = """
        let sum = 0
        for i in 1..=5 {
          sum = sum + i
        }
        let items = [10, 20, 30]
        for v in items {
          sum = sum + v
        }
        sum
        """
        result, _ = run_source(src)
        self.assertEqual(result, 75)

    def test_pipeline_mesh_plus_and_merge(self) -> None:
        src = """
        let a = cube(2) -> move(0, 1, 0) -> name("a")
        let b = sphere(radius: 1, segments: 8, rings: 6) |> move(3, 0, 0) |> name("b")
        let combined = a + b
        let list_merged = merge([a, [b]])
        [combined, list_merged]
        """
        result, _ = run_source(src)
        self.assertIsInstance(result[0], Mesh)
        self.assertEqual(result[0].part_count, 2)
        self.assertEqual(result[1].part_count, 2)

    def test_create_indented_pipeline_execution(self) -> None:
        src = (
            "create tanah = plane(16, 16, subdivisions: 4):\n"
            "    name(\"tanah\")\n"
            "create blok = cube(2):\n"
            "\tmove(0, 3, 0)\n"
            "\tname(\"blok\")\n"
            "[tanah, blok]\n"
        )
        result, _ = run_source(src)
        self.assertEqual(result[0].parts[0].name, "tanah")
        self.assertEqual(result[0].vertex_count, 25)
        self.assertEqual(result[1].parts[0].name, "blok")
        self.assertEqual(result[1].bounds(), ((-1.0, 2.0, -1.0), (1.0, 4.0, 1.0)))

    def test_runtime_error_reports_line(self) -> None:
        src = "let a = 1\nlet b = 0\nlet c = a / b"
        with self.assertRaises(EvalError) as ctx:
            run_source(src, filename="div.node")
        diag = ctx.exception.format_diagnostic()
        self.assertIn("div.node:3:", diag)
        self.assertIn("Division by zero", diag)

    def test_println_builtin(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            result, _ = run_source('println("Hello world")')
        self.assertIsNone(result)
        self.assertEqual(buf.getvalue().strip(), "Hello world")

    def test_examples_run_end_to_end(self) -> None:
        for example_name, expected_obj, min_objects in [
            ("cube.node", "out/cube.obj", 1),
            ("house.node", "out/house.obj", 5),
            ("temple.node", "out/temple.obj", 9),
        ]:
            with self.subTest(example=example_name):
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_path = Path(tmp)
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        _, interp = run_file(REPO_ROOT / "examples" / example_name, base_dir=tmp_path)
                    out_file = tmp_path / expected_obj
                    self.assertTrue(out_file.is_file(), f"Expected {out_file} to exist")
                    self.assertEqual(len(interp.exported_files), 1)
                    content = out_file.read_text(encoding="utf-8")
                    lines = content.splitlines()
                    obj_lines = [l for l in lines if l.startswith("o ")]
                    v_lines = [l for l in lines if l.startswith("v ")]
                    f_lines = [l for l in lines if l.startswith("f ")]
                    self.assertGreaterEqual(len(obj_lines), min_objects)
                    self.assertGreater(len(v_lines), 0)
                    self.assertGreater(len(f_lines), 0)
                    # Verify every face index is within 1..len(v_lines)
                    max_idx = len(v_lines)
                    for fl in f_lines:
                        for tok in fl.split()[1:]:
                            idx = int(tok)
                            self.assertGreaterEqual(idx, 1)
                            self.assertLessEqual(idx, max_idx)


if __name__ == "__main__":
    unittest.main()
