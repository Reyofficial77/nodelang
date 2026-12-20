"""Recursive-descent parser for NodeLang."""

from __future__ import annotations

from .ast_nodes import (
    AssignStmt,
    BinaryExpr,
    BlockStmt,
    CallArg,
    CallExpr,
    Expr,
    ExprStmt,
    FnStmt,
    ForStmt,
    IdentExpr,
    IfStmt,
    IndexExpr,
    LetStmt,
    ListExpr,
    LiteralExpr,
    Param,
    PipeExpr,
    Program,
    RangeExpr,
    ReturnStmt,
    Stmt,
    UnaryExpr,
)
from .errors import ParseError, Span
from .tokens import Token, TokenType


def _visual_indent(line: str) -> int:
    col = 0
    for ch in line:
        if ch == " ":
            col += 1
        elif ch == "\t":
            col += 4 - (col % 4)
        else:
            break
    return col


class Parser:
    """LL(1)/LL(2) recursive-descent parser mapping cleanly to Rust."""

    def __init__(self, tokens: list[Token], source: str = "") -> None:
        self.tokens = tokens
        self.source = source
        self.pos = 0
        self._line_indents: dict[int, int] = {}
        if source:
            for idx, line in enumerate(source.splitlines(), start=1):
                self._line_indents[idx] = _visual_indent(line)
        else:
            for tok in tokens:
                if tok.type not in (TokenType.NEWLINE, TokenType.EOF) and tok.span.line not in self._line_indents:
                    self._line_indents[tok.span.line] = max(0, tok.span.col - 1)

    def _line_indent(self, line: int) -> int:
        return self._line_indents.get(line, 0)

    # ------------------------------------------------------------------
    # Token helpers
    # ------------------------------------------------------------------

    def _peek(self, offset: int = 0) -> Token:
        idx = self.pos + offset
        if idx >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[idx]

    def _previous(self) -> Token:
        return self.tokens[max(self.pos - 1, 0)]

    def _at_end(self) -> bool:
        return self._peek().type == TokenType.EOF

    def _check(self, token_type: TokenType) -> bool:
        return self._peek().type == token_type

    def _advance(self) -> Token:
        tok = self._peek()
        if not self._at_end():
            self.pos += 1
        return tok

    def _match(self, *types: TokenType) -> Token | None:
        if self._peek().type in types:
            return self._advance()
        return None

    def _error(self, message: str, token: Token | None = None) -> ParseError:
        tok = token if token is not None else self._peek()
        return ParseError(message, tok.span, source=self.source)

    def _expect(self, token_type: TokenType, message: str) -> Token:
        if self._check(token_type):
            return self._advance()
        raise self._error(message)

    def _skip_newlines(self) -> None:
        while self._check(TokenType.NEWLINE):
            self._advance()

    def _skip_separators(self) -> None:
        while self._peek().type in (TokenType.NEWLINE, TokenType.SEMICOLON):
            self._advance()

    def _merge_span(self, start: Span, end: Span) -> Span:
        if start.line == end.line:
            length = max(1, (end.col + end.length) - start.col)
        else:
            length = start.length
        return Span(line=start.line, col=start.col, length=length, filename=start.filename)

    def _expect_stmt_end(self) -> None:
        if self._peek().type in (TokenType.NEWLINE, TokenType.SEMICOLON, TokenType.RBRACE, TokenType.EOF):
            self._skip_separators()
            return
        raise self._error(f"Expected newline or ';' after statement, got {self._peek().lexeme!r}")

    # ------------------------------------------------------------------
    # Top-level & Statements
    # ------------------------------------------------------------------

    def parse(self) -> Program:
        statements: list[Stmt] = []
        self._skip_separators()
        while not self._at_end():
            statements.append(self._parse_statement())
            self._skip_separators()
        return Program(tuple(statements))

    def _parse_statement(self) -> Stmt:
        self._skip_separators()
        tok = self._peek()

        if tok.type in (TokenType.CREATE, TokenType.LET):
            return self._parse_let_stmt()
        if tok.type == TokenType.FN:
            return self._parse_fn_stmt()
        if tok.type == TokenType.RETURN:
            return self._parse_return_stmt()
        if tok.type == TokenType.IF:
            return self._parse_if_stmt()
        if tok.type == TokenType.FOR:
            return self._parse_for_stmt()
        if tok.type == TokenType.LBRACE:
            return self._parse_block_stmt()

        # Assignment: IDENT '=' expr (must not confuse with '==')
        if tok.type == TokenType.IDENT and self._peek(1).type == TokenType.EQUAL:
            name_tok = self._advance()
            self._advance()  # consume '='
            self._skip_newlines()
            value = self._parse_expr()
            self._expect_stmt_end()
            return AssignStmt(name=name_tok.lexeme, value=value, span=name_tok.span)

        expr = self._parse_expr()
        self._expect_stmt_end()
        return ExprStmt(expr=expr, span=expr.span)

    def _parse_let_stmt(self) -> LetStmt:
        kw = self._advance()  # 'create' or 'let'
        name_tok = self._expect(TokenType.IDENT, f"Expected variable name after '{kw.lexeme}'")
        self._expect(TokenType.EQUAL, "Expected '=' after variable name")
        self._skip_newlines()
        value = self._parse_expr()
        self._expect_stmt_end()
        return LetStmt(name=name_tok.lexeme, value=value, span=kw.span)

    def _parse_fn_stmt(self) -> FnStmt:
        kw = self._advance()  # 'fn'
        name_tok = self._expect(TokenType.IDENT, "Expected function name after 'fn'")
        self._expect(TokenType.LPAREN, "Expected '(' after function name")
        self._skip_newlines()

        params: list[Param] = []
        seen_default = False
        if not self._check(TokenType.RPAREN):
            while True:
                self._skip_newlines()
                p_tok = self._expect(TokenType.IDENT, "Expected parameter name")
                default_expr: Expr | None = None
                if self._match(TokenType.EQUAL):
                    self._skip_newlines()
                    default_expr = self._parse_expr()
                    seen_default = True
                elif seen_default:
                    raise self._error(
                        f"Parameter '{p_tok.lexeme}' without default cannot follow a parameter with a default value",
                        p_tok,
                    )
                params.append(Param(name=p_tok.lexeme, default=default_expr, span=p_tok.span))
                self._skip_newlines()
                if not self._match(TokenType.COMMA):
                    break
                self._skip_newlines()
                if self._check(TokenType.RPAREN):
                    break

        self._expect(TokenType.RPAREN, "Expected ')' after parameter list")
        self._skip_newlines()
        body = self._parse_block_stmt()
        return FnStmt(name=name_tok.lexeme, params=tuple(params), body=body, span=kw.span)

    def _parse_return_stmt(self) -> ReturnStmt:
        kw = self._advance()  # 'return'
        if self._peek().type in (TokenType.NEWLINE, TokenType.SEMICOLON, TokenType.RBRACE, TokenType.EOF):
            self._skip_separators()
            return ReturnStmt(value=None, span=kw.span)
        value = self._parse_expr()
        self._expect_stmt_end()
        return ReturnStmt(value=value, span=kw.span)

    def _parse_if_stmt(self) -> IfStmt:
        kw = self._advance()  # 'if'
        self._skip_newlines()
        has_paren = bool(self._match(TokenType.LPAREN))
        self._skip_newlines()
        condition = self._parse_expr()
        if has_paren:
            self._skip_newlines()
            self._expect(TokenType.RPAREN, "Expected ')' after if condition")
        self._skip_newlines()
        then_branch = self._parse_block_stmt()

        else_branch: BlockStmt | IfStmt | None = None
        # Allow newline before 'else'
        saved = self.pos
        self._skip_newlines()
        if self._match(TokenType.ELSE):
            self._skip_newlines()
            if self._check(TokenType.IF):
                else_branch = self._parse_if_stmt()
            else:
                else_branch = self._parse_block_stmt()
        else:
            self.pos = saved

        return IfStmt(condition=condition, then_branch=then_branch, else_branch=else_branch, span=kw.span)

    def _parse_for_stmt(self) -> ForStmt:
        kw = self._advance()  # 'for'
        var_tok = self._expect(TokenType.IDENT, "Expected loop variable name after 'for'")
        self._expect(TokenType.IN, "Expected 'in' after loop variable")
        self._skip_newlines()
        iterable = self._parse_expr()
        self._skip_newlines()
        body = self._parse_block_stmt()
        return ForStmt(var_name=var_tok.lexeme, iterable=iterable, body=body, span=kw.span)

    def _parse_block_stmt(self) -> BlockStmt:
        lbrace = self._expect(TokenType.LBRACE, "Expected '{' to start block")
        statements: list[Stmt] = []
        self._skip_separators()
        while not self._check(TokenType.RBRACE) and not self._at_end():
            statements.append(self._parse_statement())
            self._skip_separators()
        self._expect(TokenType.RBRACE, "Expected '}' to close block")
        return BlockStmt(statements=tuple(statements), span=lbrace.span)

    # ------------------------------------------------------------------
    # Expressions (lowest to highest precedence)
    # ------------------------------------------------------------------

    def _parse_expr(self) -> Expr:
        return self._parse_pipe()

    def _peek_past_newlines_is_pipe(self) -> int | None:
        offset = 0
        while self._peek(offset).type == TokenType.NEWLINE:
            offset += 1
        if self._peek(offset).type in (TokenType.ARROW, TokenType.PIPE_GT):
            return offset
        return None

    def _peek_past_newlines(self) -> tuple[int, Token]:
        offset = 0
        while self._peek(offset).type == TokenType.NEWLINE:
            offset += 1
        return offset, self._peek(offset)

    def _parse_pipe(self) -> Expr:
        expr = self._parse_or()
        while True:
            pipe_offset = self._peek_past_newlines_is_pipe()
            if pipe_offset is not None:
                self.pos += pipe_offset
                self._advance()  # consume '->' or '|>'
                self._skip_newlines()
                right = self._parse_or()
                expr = PipeExpr(left=expr, right=right, span=self._merge_span(expr.span, right.span))
                continue

            if self._check(TokenType.COLON) and self._peek(1).type == TokenType.NEWLINE:
                colon_tok = self._advance()  # consume ':'
                base_indent = min(
                    self._line_indent(expr.span.line),
                    self._line_indent(colon_tok.span.line),
                )
                nl_offset, first_step = self._peek_past_newlines()
                if (
                    first_step.type in (TokenType.EOF, TokenType.RBRACE)
                    or self._line_indent(first_step.span.line) <= base_indent
                ):
                    raise self._error(
                        "Expected an indented pipeline step after ':'",
                        colon_tok,
                    )
                self.pos += nl_offset
                while True:
                    step = self._parse_or()
                    expr = PipeExpr(left=expr, right=step, span=self._merge_span(expr.span, step.span))
                    # Allow optional inline '->' or '|>' on the same indented step line (left-associative)
                    while self._peek().type in (TokenType.ARROW, TokenType.PIPE_GT):
                        self._advance()
                        chained = self._parse_or()
                        expr = PipeExpr(left=expr, right=chained, span=self._merge_span(expr.span, chained.span))

                    next_offset, next_tok = self._peek_past_newlines()
                    if (
                        next_tok.type in (TokenType.EOF, TokenType.RBRACE)
                        or self._line_indent(next_tok.span.line) <= base_indent
                    ):
                        # Leave trailing newline for _expect_stmt_end()
                        break
                    self.pos += next_offset
                continue

            break
        return expr

    def _parse_or(self) -> Expr:
        expr = self._parse_and()
        while op := self._match(TokenType.OR_OR):
            self._skip_newlines()
            right = self._parse_and()
            expr = BinaryExpr(expr, op.lexeme, right, self._merge_span(expr.span, right.span))
        return expr

    def _parse_and(self) -> Expr:
        expr = self._parse_equality()
        while op := self._match(TokenType.AND_AND):
            self._skip_newlines()
            right = self._parse_equality()
            expr = BinaryExpr(expr, op.lexeme, right, self._merge_span(expr.span, right.span))
        return expr

    def _parse_equality(self) -> Expr:
        expr = self._parse_comparison()
        while op := self._match(TokenType.EQUAL_EQUAL, TokenType.BANG_EQUAL):
            self._skip_newlines()
            right = self._parse_comparison()
            expr = BinaryExpr(expr, op.lexeme, right, self._merge_span(expr.span, right.span))
        return expr

    def _parse_comparison(self) -> Expr:
        expr = self._parse_range()
        while op := self._match(
            TokenType.LESS,
            TokenType.LESS_EQUAL,
            TokenType.GREATER,
            TokenType.GREATER_EQUAL,
        ):
            self._skip_newlines()
            right = self._parse_range()
            expr = BinaryExpr(expr, op.lexeme, right, self._merge_span(expr.span, right.span))
        return expr

    def _parse_range(self) -> Expr:
        expr = self._parse_term()
        if op := self._match(TokenType.DOT_DOT, TokenType.DOT_DOT_EQ):
            self._skip_newlines()
            end = self._parse_term()
            expr = RangeExpr(
                start=expr,
                end=end,
                inclusive=(op.type == TokenType.DOT_DOT_EQ),
                span=self._merge_span(expr.span, end.span),
            )
        return expr

    def _parse_term(self) -> Expr:
        expr = self._parse_factor()
        while op := self._match(TokenType.PLUS, TokenType.MINUS):
            self._skip_newlines()
            right = self._parse_factor()
            expr = BinaryExpr(expr, op.lexeme, right, self._merge_span(expr.span, right.span))
        return expr

    def _parse_factor(self) -> Expr:
        expr = self._parse_unary()
        while op := self._match(TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            self._skip_newlines()
            right = self._parse_unary()
            expr = BinaryExpr(expr, op.lexeme, right, self._merge_span(expr.span, right.span))
        return expr

    def _parse_unary(self) -> Expr:
        if op := self._match(TokenType.MINUS, TokenType.BANG):
            self._skip_newlines()
            operand = self._parse_unary()
            return UnaryExpr(op.lexeme, operand, self._merge_span(op.span, operand.span))
        return self._parse_postfix()

    def _parse_postfix(self) -> Expr:
        expr = self._parse_primary()
        while True:
            if self._match(TokenType.LPAREN):
                args = self._parse_call_args()
                rparen = self._expect(TokenType.RPAREN, "Expected ')' after arguments")
                expr = CallExpr(callee=expr, args=tuple(args), span=self._merge_span(expr.span, rparen.span))
            elif self._match(TokenType.LBRACKET):
                self._skip_newlines()
                index = self._parse_expr()
                self._skip_newlines()
                rbracket = self._expect(TokenType.RBRACKET, "Expected ']' after index")
                expr = IndexExpr(target=expr, index=index, span=self._merge_span(expr.span, rbracket.span))
            else:
                break
        return expr

    def _parse_call_args(self) -> list[CallArg]:
        args: list[CallArg] = []
        seen_named = False
        self._skip_newlines()
        if self._check(TokenType.RPAREN):
            return args

        while True:
            self._skip_newlines()
            if self._peek().type == TokenType.IDENT and self._peek(1).type in (TokenType.COLON, TokenType.EQUAL):
                name_tok = self._advance()
                self._advance()  # consume ':' or '='
                self._skip_newlines()
                value = self._parse_expr()
                seen_named = True
                args.append(CallArg(name=name_tok.lexeme, value=value, span=name_tok.span))
            else:
                value = self._parse_expr()
                if seen_named:
                    raise ParseError(
                        "Positional argument cannot follow a named argument",
                        value.span,
                        source=self.source,
                    )
                args.append(CallArg(name=None, value=value, span=value.span))

            self._skip_newlines()
            if not self._match(TokenType.COMMA):
                break
            self._skip_newlines()
            if self._check(TokenType.RPAREN):
                break

        return args

    def _parse_primary(self) -> Expr:
        tok = self._peek()

        if tok.type in (TokenType.INT, TokenType.FLOAT, TokenType.STRING, TokenType.TRUE, TokenType.FALSE, TokenType.NULL):
            self._advance()
            return LiteralExpr(value=tok.literal, span=tok.span)

        if tok.type == TokenType.IDENT:
            self._advance()
            return IdentExpr(name=tok.lexeme, span=tok.span)

        if tok.type == TokenType.LBRACKET:
            lbracket = self._advance()
            elements: list[Expr] = []
            self._skip_newlines()
            if not self._check(TokenType.RBRACKET):
                while True:
                    self._skip_newlines()
                    elements.append(self._parse_expr())
                    self._skip_newlines()
                    if not self._match(TokenType.COMMA):
                        break
                    self._skip_newlines()
                    if self._check(TokenType.RBRACKET):
                        break
            rbracket = self._expect(TokenType.RBRACKET, "Expected ']' to close list")
            return ListExpr(elements=tuple(elements), span=self._merge_span(lbracket.span, rbracket.span))

        if tok.type == TokenType.LPAREN:
            self._advance()
            self._skip_newlines()
            expr = self._parse_expr()
            self._skip_newlines()
            self._expect(TokenType.RPAREN, "Expected ')' after expression")
            return expr

        if tok.type == TokenType.EOF:
            raise self._error("Unexpected end of input", tok)
        raise self._error(f"Unexpected token {tok.lexeme!r}", tok)


def parse(tokens: list[Token], source: str = "") -> Program:
    """Parse a token stream into a Program AST."""
    return Parser(tokens, source=source).parse()
