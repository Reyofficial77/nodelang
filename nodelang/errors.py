"""Source spans and structured diagnostics for NodeLang."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    """1-based source location matching a future Rust Span struct."""

    line: int
    col: int
    length: int = 1
    filename: str = "<stdin>"


class NodeLangError(Exception):
    """Base error with source span and human-readable diagnostic formatting."""

    kind: str = "Error"

    def __init__(
        self,
        message: str,
        span: Span | None = None,
        source: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.span = span
        self.source = source

    def format_diagnostic(self) -> str:
        if self.span is None:
            return f"{self.kind}: {self.message}"

        header = f"{self.kind} at {self.span.filename}:{self.span.line}:{self.span.col}: {self.message}"
        if not self.source:
            return header

        lines = self.source.splitlines()
        if 1 <= self.span.line <= len(lines):
            src_line = lines[self.span.line - 1]
            gutter = str(self.span.line)
            padding = " " * max(self.span.col - 1, 0)
            carets = "^" * max(self.span.length, 1)
            return (
                f"{header}\n"
                f"{' ' * len(gutter)} |\n"
                f"{gutter} | {src_line}\n"
                f"{' ' * len(gutter)} | {padding}{carets}"
            )
        return header

    def __str__(self) -> str:
        return self.format_diagnostic()


class LexError(NodeLangError):
    kind = "LexError"


class ParseError(NodeLangError):
    kind = "ParseError"


class EvalError(NodeLangError):
    kind = "EvalError"
