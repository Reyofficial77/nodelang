"""NodeLang v0.1: a small 3D-modeling programming language."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .cloner import AREA_TYPES, materialize_clones
from .exporters import EXPORT_FORMATS, export_mesh
from .geometry import Mesh, MeshPart, export_obj, to_obj
from .importers import IMPORT_EXTENSIONS, load_mesh
from .interpreter import Interpreter
from .lexer import tokenize
from .parser import parse

__version__ = "0.1.1"

__all__ = [
    "__version__",
    "AREA_TYPES",
    "EXPORT_FORMATS",
    "IMPORT_EXTENSIONS",
    "Interpreter",
    "Mesh",
    "MeshPart",
    "export_mesh",
    "export_obj",
    "load_mesh",
    "materialize_clones",
    "parse",
    "run_file",
    "run_source",
    "to_obj",
    "tokenize",
]


def run_source(
    source: str,
    *,
    filename: str = "<stdin>",
    interpreter: Interpreter | None = None,
    base_dir: Path | None = None,
) -> tuple[Any, Interpreter]:
    """Lex, parse, and evaluate NodeLang source code."""
    tokens = tokenize(source, filename=filename)
    program = parse(tokens, source=source)
    interp = interpreter if interpreter is not None else Interpreter(base_dir=base_dir)
    result = interp.execute(program, source=source, filename=filename)
    return result, interp


def run_file(
    filepath: str | Path,
    *,
    interpreter: Interpreter | None = None,
    base_dir: Path | None = None,
) -> tuple[Any, Interpreter]:
    """Read and execute a .node source file."""
    path = Path(filepath)
    source = path.read_text(encoding="utf-8")
    return run_source(
        source,
        filename=str(path),
        interpreter=interpreter,
        base_dir=base_dir,
    )
