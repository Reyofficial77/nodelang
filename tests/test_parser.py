import unittest

from nodelang.ast_nodes import (
    AssignStmt,
    BinaryExpr,
    CallExpr,
    ExprStmt,
    FnStmt,
    ForStmt,
    IfStmt,
    PipeExpr,
    RangeExpr,
    format_ast,
)
from nodelang.errors import ParseError
from nodelang.lexer import tokenize
from nodelang.parser import parse


class TestParser(unittest.TestCase):
    def _parse(self, src: str):
        return parse(tokenize(src, filename="test.node"), source=src)

    def test_operator_precedence(self) -> None:
        prog = self._parse("1 + 2 * 3")
        expr = prog.statements[0].expr
        self.assertIsInstance(expr, BinaryExpr)
        self.assertEqual(expr.op, "+")
        self.assertIsInstance(expr.right, BinaryExpr)
        self.assertEqual(expr.right.op, "*")

    def test_multiline_pipeline_chaining(self) -> None:
        src = """
        cube(4)
          -> move(1, 2, 3)
          |> rotate(0, 45, 0)
          -> export("out.obj")
        """
        prog = self._parse(src)
        self.assertEqual(len(prog.statements), 1)
        expr = prog.statements[0].expr
        self.assertIsInstance(expr, PipeExpr)
        self.assertIsInstance(expr.left, PipeExpr)
        self.assertIsInstance(expr.left.left, PipeExpr)
        self.assertIn("Pipe", format_ast(prog))

    def test_positional_and_named_args(self) -> None:
        prog = self._parse("cylinder(1, height: 3, segments = 12)")
        call = prog.statements[0].expr
        self.assertIsInstance(call, CallExpr)
        self.assertEqual([a.name for a in call.args], [None, "height", "segments"])

    def test_positional_after_named_rejected(self) -> None:
        with self.assertRaises(ParseError) as ctx:
            self._parse("cylinder(radius: 1, 2)")
        self.assertIn("Positional argument cannot follow", ctx.exception.message)

    def test_fn_default_params(self) -> None:
        prog = self._parse("fn tower(h = 4, r = 1) { return cylinder(r, h) }")
        fn = prog.statements[0]
        self.assertIsInstance(fn, FnStmt)
        self.assertEqual(fn.name, "tower")
        self.assertEqual(len(fn.params), 2)
        self.assertIsNotNone(fn.params[0].default)

    def test_fn_non_default_after_default_rejected(self) -> None:
        with self.assertRaises(ParseError):
            self._parse("fn bad(a = 1, b) { return a + b }")

    def test_if_else_if_else(self) -> None:
        src = """
        if x < 0 {
          y = -1
        } else if x == 0 {
          y = 0
        } else {
          y = 1
        }
        """
        prog = self._parse(src)
        stmt = prog.statements[0]
        self.assertIsInstance(stmt, IfStmt)
        self.assertIsInstance(stmt.else_branch, IfStmt)
        self.assertIsNotNone(stmt.else_branch.else_branch)

    def test_for_range_and_assign_vs_eq(self) -> None:
        prog = self._parse("x = 1\nx == 1\nfor i in 0..=4 { x = x + i }")
        self.assertIsInstance(prog.statements[0], AssignStmt)
        self.assertIsInstance(prog.statements[1], ExprStmt)
        self.assertIsInstance(prog.statements[1].expr, BinaryExpr)
        for_stmt = prog.statements[2]
        self.assertIsInstance(for_stmt, ForStmt)
        self.assertIsInstance(for_stmt.iterable, RangeExpr)
        self.assertTrue(for_stmt.iterable.inclusive)

    def test_create_and_indented_pipeline_spaces_and_tabs(self) -> None:
        src = (
            "create tanah = plane(16, 16, subdivisions: 4):\n"
            "    name(\"tanah\")\n"
            "    move(0, -1, 0)\n"
            "\n"
            "create kubus = cube(4):\n"
            "\t// comment inside pipeline\n"
            "\trotate(0, 45, 0)\n"
            "\n"
            "\tname(\"kubus\")\n"
        )
        prog = self._parse(src)
        self.assertEqual(len(prog.statements), 2)
        self.assertEqual(prog.statements[0].name, "tanah")
        self.assertIsInstance(prog.statements[0].value, PipeExpr)
        self.assertIsInstance(prog.statements[0].value.left, PipeExpr)
        self.assertEqual(prog.statements[1].name, "kubus")
        self.assertIsInstance(prog.statements[1].value, PipeExpr)

    def test_indented_pipeline_inside_fn_and_for(self) -> None:
        src = (
            "fn pilar(h = 4) {\n"
            "    create b = cylinder(1, h):\n"
            "        move(0, h / 2, 0)\n"
            "        name(\"pilar\")\n"
            "    return b\n"
            "}\n"
            "for i in 0..2 {\n"
            "    create p = pilar(5):\n"
            "        move(i * 3, 0, 0)\n"
            "}\n"
        )
        prog = self._parse(src)
        self.assertEqual(len(prog.statements), 2)
        fn = prog.statements[0]
        self.assertEqual(len(fn.body.statements), 2)
        self.assertIsInstance(fn.body.statements[0].value, PipeExpr)

    def test_indented_pipeline_requires_indented_step(self) -> None:
        with self.assertRaises(ParseError) as ctx:
            self._parse("create a = cube(2):\nname(\"a\")\n")
        self.assertIn("indented pipeline step", ctx.exception.message)


if __name__ == "__main__":
    unittest.main()
