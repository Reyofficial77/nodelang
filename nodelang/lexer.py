"""Lexer (tokenizer) for NodeLang."""

from __future__ import annotations

from typing import Any

from .errors import LexError, Span
from .tokens import KEYWORDS, Token, TokenType

_SINGLE_CHAR_TOKENS: dict[str, TokenType] = {
    "+": TokenType.PLUS,
    "*": TokenType.STAR,
    "%": TokenType.PERCENT,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    "{": TokenType.LBRACE,
    "}": TokenType.RBRACE,
    "[": TokenType.LBRACKET,
    "]": TokenType.RBRACKET,
    ",": TokenType.COMMA,
    ":": TokenType.COLON,
    ";": TokenType.SEMICOLON,
}

_STRING_ESCAPES: dict[str, str] = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    '"': '"',
    "\\": "\\",
}


class Lexer:
    """Hand-written scanner designed to port 1:1 to Rust."""

    def __init__(self, source: str, filename: str = "<stdin>") -> None:
        self.source = source
        self.filename = filename
        self.length = len(source)
        self.pos = 0
        self.line = 1
        self.col = 1
        self.tokens: list[Token] = []

    def _at_end(self) -> bool:
        return self.pos >= self.length

    def _peek(self, offset: int = 0) -> str:
        idx = self.pos + offset
        if idx >= self.length:
            return "\0"
        return self.source[idx]

    def _advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        elif ch == "\t":
            self.col += 4 - ((self.col - 1) % 4)
        else:
            self.col += 1
        return ch

    def _emit(
        self,
        token_type: TokenType,
        lexeme: str,
        line: int,
        col: int,
        length: int | None = None,
        literal: Any = None,
    ) -> None:
        span = Span(
            line=line,
            col=col,
            length=len(lexeme) if length is None else length,
            filename=self.filename,
        )
        self.tokens.append(Token(token_type, lexeme, literal, span))

    def _error(self, message: str, line: int, col: int, length: int = 1) -> LexError:
        return LexError(
            message,
            Span(line=line, col=col, length=length, filename=self.filename),
            source=self.source,
        )

    def _skip_line_comment(self) -> None:
        while not self._at_end() and self._peek() not in ("\n", "\r"):
            self._advance()

    def _skip_block_comment(self, start_line: int, start_col: int) -> None:
        # Consume /* already done by caller
        depth = 1
        while not self._at_end() and depth > 0:
            ch = self._peek()
            if ch == "/" and self._peek(1) == "*":
                self._advance()
                self._advance()
                depth += 1
            elif ch == "*" and self._peek(1) == "/":
                self._advance()
                self._advance()
                depth -= 1
            else:
                self._advance()
        if depth > 0:
            raise self._error("Unterminated block comment", start_line, start_col, 2)

    def _read_string(self, start_line: int, start_col: int) -> None:
        chars: list[str] = []
        start_pos = self.pos - 1
        while not self._at_end():
            ch = self._advance()
            if ch == '"':
                lexeme = self.source[start_pos : self.pos]
                self._emit(
                    TokenType.STRING,
                    lexeme,
                    start_line,
                    start_col,
                    len(lexeme),
                    literal="".join(chars),
                )
                return
            if ch == "\\":
                if self._at_end():
                    break
                esc_line, esc_col = self.line, self.col
                esc = self._advance()
                if esc not in _STRING_ESCAPES:
                    raise self._error(
                        f"Unknown escape sequence '\\{esc}'",
                        esc_line,
                        esc_col - 1,
                        2,
                    )
                chars.append(_STRING_ESCAPES[esc])
            else:
                chars.append(ch)
        raise self._error("Unterminated string literal", start_line, start_col, 1)

    def _read_number(self, start_pos: int, start_line: int, start_col: int) -> None:
        is_float = False
        while not self._at_end() and (self._peek().isdigit() or self._peek() == "_"):
            self._advance()

        # Only treat '.' as decimal separator if followed by a digit (keeps 0..6 intact).
        if self._peek() == "." and self._peek(1).isdigit():
            is_float = True
            self._advance()  # consume '.'
            while not self._at_end() and (self._peek().isdigit() or self._peek() == "_"):
                self._advance()

        # Scientific notation (e.g. 1e-5, 2.5E3)
        if self._peek() in ("e", "E"):
            next1 = self._peek(1)
            next2 = self._peek(2)
            if next1.isdigit() or (next1 in ("+", "-") and next2.isdigit()):
                is_float = True
                self._advance()  # consume e/E
                if self._peek() in ("+", "-"):
                    self._advance()
                while not self._at_end() and (self._peek().isdigit() or self._peek() == "_"):
                    self._advance()

        lexeme = self.source[start_pos : self.pos]
        cleaned = lexeme.replace("_", "")
        if is_float:
            self._emit(TokenType.FLOAT, lexeme, start_line, start_col, len(lexeme), float(cleaned))
        else:
            self._emit(TokenType.INT, lexeme, start_line, start_col, len(lexeme), int(cleaned))

    def _read_identifier(self, start_pos: int, start_line: int, start_col: int) -> None:
        while not self._at_end() and (self._peek().isalnum() or self._peek() == "_"):
            self._advance()
        lexeme = self.source[start_pos : self.pos]
        tok_type = KEYWORDS.get(lexeme, TokenType.IDENT)
        literal: Any = None
        if tok_type == TokenType.TRUE:
            literal = True
        elif tok_type == TokenType.FALSE:
            literal = False
        elif tok_type == TokenType.NULL:
            literal = None
        self._emit(tok_type, lexeme, start_line, start_col, len(lexeme), literal)

    def tokenize(self) -> list[Token]:
        while not self._at_end():
            start_pos = self.pos
            start_line = self.line
            start_col = self.col
            ch = self._advance()

            if ch in (" ", "\t"):
                continue

            if ch == "\r":
                if self._peek() == "\n":
                    self._advance()
                else:
                    self.line += 1
                    self.col = 1
                self._emit(TokenType.NEWLINE, "\n", start_line, start_col, 1)
                continue

            if ch == "\n":
                self._emit(TokenType.NEWLINE, "\n", start_line, start_col, 1)
                continue

            if ch == "#":
                self._skip_line_comment()
                continue

            if ch == "/":
                nxt = self._peek()
                if nxt == "/":
                    self._advance()
                    self._skip_line_comment()
                    continue
                if nxt == "*":
                    self._advance()
                    self._skip_block_comment(start_line, start_col)
                    continue
                self._emit(TokenType.SLASH, "/", start_line, start_col, 1)
                continue

            if ch == "-":
                if self._peek() == ">":
                    self._advance()
                    self._emit(TokenType.ARROW, "->", start_line, start_col, 2)
                else:
                    self._emit(TokenType.MINUS, "-", start_line, start_col, 1)
                continue

            if ch == "|":
                if self._peek() == ">":
                    self._advance()
                    self._emit(TokenType.PIPE_GT, "|>", start_line, start_col, 2)
                elif self._peek() == "|":
                    self._advance()
                    self._emit(TokenType.OR_OR, "||", start_line, start_col, 2)
                else:
                    raise self._error("Unexpected character '|'; did you mean '|>' or '||'?", start_line, start_col)
                continue

            if ch == "&":
                if self._peek() == "&":
                    self._advance()
                    self._emit(TokenType.AND_AND, "&&", start_line, start_col, 2)
                else:
                    raise self._error("Unexpected character '&'; did you mean '&&'?", start_line, start_col)
                continue

            if ch == "=":
                if self._peek() == "=":
                    self._advance()
                    self._emit(TokenType.EQUAL_EQUAL, "==", start_line, start_col, 2)
                else:
                    self._emit(TokenType.EQUAL, "=", start_line, start_col, 1)
                continue

            if ch == "!":
                if self._peek() == "=":
                    self._advance()
                    self._emit(TokenType.BANG_EQUAL, "!=", start_line, start_col, 2)
                else:
                    self._emit(TokenType.BANG, "!", start_line, start_col, 1)
                continue

            if ch == "<":
                if self._peek() == "=":
                    self._advance()
                    self._emit(TokenType.LESS_EQUAL, "<=", start_line, start_col, 2)
                else:
                    self._emit(TokenType.LESS, "<", start_line, start_col, 1)
                continue

            if ch == ">":
                if self._peek() == "=":
                    self._advance()
                    self._emit(TokenType.GREATER_EQUAL, ">=", start_line, start_col, 2)
                else:
                    self._emit(TokenType.GREATER, ">", start_line, start_col, 1)
                continue

            if ch == ".":
                if self._peek() == ".":
                    self._advance()
                    if self._peek() == "=":
                        self._advance()
                        self._emit(TokenType.DOT_DOT_EQ, "..=", start_line, start_col, 3)
                    else:
                        self._emit(TokenType.DOT_DOT, "..", start_line, start_col, 2)
                else:
                    raise self._error("Unexpected character '.'; did you mean '..' or a float like '0.5'?", start_line, start_col)
                continue

            if ch == '"':
                self._read_string(start_line, start_col)
                continue

            single = _SINGLE_CHAR_TOKENS.get(ch)
            if single is not None:
                self._emit(single, ch, start_line, start_col, 1)
                continue

            if ch.isdigit():
                self._read_number(start_pos, start_line, start_col)
                continue

            if ch.isalpha() or ch == "_":
                self._read_identifier(start_pos, start_line, start_col)
                continue

            raise self._error(f"Unexpected character {ch!r}", start_line, start_col, 1)

        self._emit(TokenType.EOF, "", self.line, self.col, 1)
        return self.tokens


def tokenize(source: str, filename: str = "<stdin>") -> list[Token]:
    """Tokenize NodeLang source text into a list of Tokens ending in EOF."""
    return Lexer(source, filename=filename).tokenize()
