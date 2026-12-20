"""Immutable AST nodes for NodeLang (mirroring future Rust enums/structs)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Union

from .errors import Span


# ---------------------------------------------------------------------------
# Expressions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class LiteralExpr:
    value: Any  # int | float | str | bool | None
    span: Span


@dataclass(frozen=True)
class IdentExpr:
    name: str
    span: Span


@dataclass(frozen=True)
class ListExpr:
    elements: tuple[Expr, ...]
    span: Span


@dataclass(frozen=True)
class UnaryExpr:
    op: str
    operand: Expr
    span: Span


@dataclass(frozen=True)
class BinaryExpr:
    left: Expr
    op: str
    right: Expr
    span: Span


@dataclass(frozen=True)
class RangeExpr:
    start: Expr
    end: Expr
    inclusive: bool
    span: Span


@dataclass(frozen=True)
class PipeExpr:
    left: Expr
    right: Expr
    span: Span


@dataclass(frozen=True)
class CallArg:
    name: str | None
    value: Expr
    span: Span


@dataclass(frozen=True)
class CallExpr:
    callee: Expr
    args: tuple[CallArg, ...]
    span: Span


@dataclass(frozen=True)
class IndexExpr:
    target: Expr
    index: Expr
    span: Span


Expr = Union[
    LiteralExpr,
    IdentExpr,
    ListExpr,
    UnaryExpr,
    BinaryExpr,
    RangeExpr,
    PipeExpr,
    CallExpr,
    IndexExpr,
]


# ---------------------------------------------------------------------------
# Statements
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Param:
    name: str
    default: Expr | None
    span: Span


@dataclass(frozen=True)
class LetStmt:
    name: str
    value: Expr
    span: Span


@dataclass(frozen=True)
class AssignStmt:
    name: str
    value: Expr
    span: Span


@dataclass(frozen=True)
class BlockStmt:
    statements: tuple[Stmt, ...]
    span: Span


@dataclass(frozen=True)
class FnStmt:
    name: str
    params: tuple[Param, ...]
    body: BlockStmt
    span: Span


@dataclass(frozen=True)
class ReturnStmt:
    value: Expr | None
    span: Span


@dataclass(frozen=True)
class IfStmt:
    condition: Expr
    then_branch: BlockStmt
    else_branch: BlockStmt | IfStmt | None
    span: Span


@dataclass(frozen=True)
class ForStmt:
    var_name: str
    iterable: Expr
    body: BlockStmt
    span: Span


@dataclass(frozen=True)
class ExprStmt:
    expr: Expr
    span: Span


Stmt = Union[
    LetStmt,
    AssignStmt,
    FnStmt,
    ReturnStmt,
    IfStmt,
    ForStmt,
    BlockStmt,
    ExprStmt,
]


@dataclass(frozen=True)
class Program:
    statements: tuple[Stmt, ...]


# ---------------------------------------------------------------------------
# Pretty printer
# ---------------------------------------------------------------------------

def format_ast(node: Any, indent: int = 0) -> str:
    """Format an AST node as a readable indented tree."""
    pad = "  " * indent
    if isinstance(node, Program):
        if not node.statements:
            return f"{pad}Program []"
        lines = [f"{pad}Program"]
        for stmt in node.statements:
            lines.append(format_ast(stmt, indent + 1))
        return "\n".join(lines)

    if isinstance(node, LetStmt):
        return f"{pad}Let({node.name})\n{format_ast(node.value, indent + 1)}"

    if isinstance(node, AssignStmt):
        return f"{pad}Assign({node.name})\n{format_ast(node.value, indent + 1)}"

    if isinstance(node, FnStmt):
        params = ", ".join(
            p.name if p.default is None else f"{p.name}=..."
            for p in node.params
        )
        lines = [f"{pad}Fn({node.name}({params}))"]
        for p in node.params:
            if p.default is not None:
                lines.append(f"{pad}  Default({p.name})")
                lines.append(format_ast(p.default, indent + 2))
        lines.append(format_ast(node.body, indent + 1))
        return "\n".join(lines)

    if isinstance(node, ReturnStmt):
        if node.value is None:
            return f"{pad}Return()"
        return f"{pad}Return\n{format_ast(node.value, indent + 1)}"

    if isinstance(node, IfStmt):
        lines = [f"{pad}If"]
        lines.append(f"{pad}  Cond")
        lines.append(format_ast(node.condition, indent + 2))
        lines.append(f"{pad}  Then")
        lines.append(format_ast(node.then_branch, indent + 2))
        if node.else_branch is not None:
            lines.append(f"{pad}  Else")
            lines.append(format_ast(node.else_branch, indent + 2))
        return "\n".join(lines)

    if isinstance(node, ForStmt):
        return (
            f"{pad}For({node.var_name})\n"
            f"{pad}  In\n{format_ast(node.iterable, indent + 2)}\n"
            f"{format_ast(node.body, indent + 1)}"
        )

    if isinstance(node, BlockStmt):
        if not node.statements:
            return f"{pad}Block []"
        lines = [f"{pad}Block"]
        for s in node.statements:
            lines.append(format_ast(s, indent + 1))
        return "\n".join(lines)

    if isinstance(node, ExprStmt):
        return f"{pad}ExprStmt\n{format_ast(node.expr, indent + 1)}"

    if isinstance(node, PipeExpr):
        return (
            f"{pad}Pipe\n"
            f"{format_ast(node.left, indent + 1)}\n"
            f"{format_ast(node.right, indent + 1)}"
        )

    if isinstance(node, BinaryExpr):
        return (
            f"{pad}Binary({node.op})\n"
            f"{format_ast(node.left, indent + 1)}\n"
            f"{format_ast(node.right, indent + 1)}"
        )

    if isinstance(node, UnaryExpr):
        return f"{pad}Unary({node.op})\n{format_ast(node.operand, indent + 1)}"

    if isinstance(node, RangeExpr):
        op = "..=" if node.inclusive else ".."
        return (
            f"{pad}Range({op})\n"
            f"{format_ast(node.start, indent + 1)}\n"
            f"{format_ast(node.end, indent + 1)}"
        )

    if isinstance(node, CallExpr):
        lines = [f"{pad}Call", format_ast(node.callee, indent + 1)]
        for arg in node.args:
            if arg.name is not None:
                lines.append(f"{pad}  Arg({arg.name}:)")
                lines.append(format_ast(arg.value, indent + 2))
            else:
                lines.append(f"{pad}  Arg")
                lines.append(format_ast(arg.value, indent + 2))
        return "\n".join(lines)

    if isinstance(node, IndexExpr):
        return (
            f"{pad}Index\n"
            f"{format_ast(node.target, indent + 1)}\n"
            f"{format_ast(node.index, indent + 1)}"
        )

    if isinstance(node, ListExpr):
        if not node.elements:
            return f"{pad}List []"
        lines = [f"{pad}List"]
        for el in node.elements:
            lines.append(format_ast(el, indent + 1))
        return "\n".join(lines)

    if isinstance(node, IdentExpr):
        return f"{pad}Ident({node.name})"

    if isinstance(node, LiteralExpr):
        return f"{pad}Literal({node.value!r})"

    return f"{pad}{node!r}"
