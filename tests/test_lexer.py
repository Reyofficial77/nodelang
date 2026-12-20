import unittest

from nodelang.errors import LexError
from nodelang.lexer import tokenize
from nodelang.tokens import TokenType


class TestLexer(unittest.TestCase):
    def test_literals_and_keywords(self) -> None:
        src = 'let x = 42\nlet y = 3.14\nlet s = "hi\\n\\"node\\""\nlet ok = true\nlet no = false\nlet z = null'
        toks = [t for t in tokenize(src) if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        types = [t.type for t in toks]
        self.assertEqual(
            types,
            [
                TokenType.LET, TokenType.IDENT, TokenType.EQUAL, TokenType.INT,
                TokenType.LET, TokenType.IDENT, TokenType.EQUAL, TokenType.FLOAT,
                TokenType.LET, TokenType.IDENT, TokenType.EQUAL, TokenType.STRING,
                TokenType.LET, TokenType.IDENT, TokenType.EQUAL, TokenType.TRUE,
                TokenType.LET, TokenType.IDENT, TokenType.EQUAL, TokenType.FALSE,
                TokenType.LET, TokenType.IDENT, TokenType.EQUAL, TokenType.NULL,
            ],
        )
        self.assertEqual(toks[3].literal, 42)
        self.assertAlmostEqual(toks[7].literal, 3.14)
        self.assertEqual(toks[11].literal, 'hi\n"node"')
        self.assertIs(toks[15].literal, True)
        self.assertIs(toks[19].literal, False)
        self.assertIsNone(toks[23].literal)

    def test_range_vs_float(self) -> None:
        toks = [t for t in tokenize("0..6 0..=6 0.5") if t.type != TokenType.EOF]
        self.assertEqual(
            [(t.type, t.lexeme) for t in toks],
            [
                (TokenType.INT, "0"),
                (TokenType.DOT_DOT, ".."),
                (TokenType.INT, "6"),
                (TokenType.INT, "0"),
                (TokenType.DOT_DOT_EQ, "..="),
                (TokenType.INT, "6"),
                (TokenType.FLOAT, "0.5"),
            ],
        )

    def test_pipes_and_comments(self) -> None:
        src = """
        // single slash comment
        # hash comment
        /* nested /* block */ comment */
        cube(4) -> move(1, 2, 3) |> export("a.obj")
        """
        toks = [t for t in tokenize(src) if t.type not in (TokenType.NEWLINE, TokenType.EOF)]
        types = [t.type for t in toks]
        self.assertIn(TokenType.ARROW, types)
        self.assertIn(TokenType.PIPE_GT, types)
        self.assertEqual(toks[0].lexeme, "cube")
        self.assertEqual(toks[0].span.line, 5)
        self.assertEqual(toks[0].span.col, 9)

    def test_crlf_line_tracking(self) -> None:
        toks = tokenize("a\r\nb\r\nc")
        idents = [t for t in toks if t.type == TokenType.IDENT]
        self.assertEqual([(t.lexeme, t.span.line, t.span.col) for t in idents], [("a", 1, 1), ("b", 2, 1), ("c", 3, 1)])

    def test_invalid_character_raises_lex_error(self) -> None:
        with self.assertRaises(LexError) as ctx:
            tokenize("let x = @", filename="bad.node")
        diag = ctx.exception.format_diagnostic()
        self.assertIn("bad.node:1:9", diag)
        self.assertIn("^", diag)

    def test_unterminated_string_raises_lex_error(self) -> None:
        with self.assertRaises(LexError):
            tokenize('let s = "hello')


if __name__ == "__main__":
    unittest.main()
