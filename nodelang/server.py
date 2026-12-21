"""Pure-Python HTTP backend for NodeLang 3D Studio (localhost:6969).

Serves a 3dviewer.net-inspired WebGL 3D viewer, workspace file browser, and
built-in NodeLang code editor with realtime preview — zero external packages.
"""

from __future__ import annotations

import base64
import io
import json
import mimetypes
import os
import shutil
import socket
import string
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from contextlib import redirect_stdout
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import __version__
from .decompiler import decompile_mesh_to_nodelang
from .errors import NodeLangError
from .exporters import EXPORT_FORMATS, EXTENSION_TO_FORMAT, FORMAT_BY_KEY, _image_mime_type, triangulate_face, triangle_normal
from .geometry import Mesh, compute_triangle_uvs, part_bounds
from .importers import IMPORT_EXTENSIONS, load_mesh
from .interpreter import Interpreter
from .lexer import tokenize
from .parser import parse

STUDIO_DIR = Path(__file__).resolve().parent / "studio"
REPO_LOGO = Path(__file__).resolve().parent.parent / "logo" / "node-lang.png"
MODEL_EXT_SET = frozenset(ext.lower() for ext in IMPORT_EXTENSIONS)
SKIP_DIRS = frozenset({"__pycache__", ".git", "node_modules", "target", "build", "dist", ".venv", "venv"})


def mesh_to_viewer_json(mesh: Mesh) -> dict[str, Any]:
    """Serialize a Mesh into flat typed-array-friendly JSON for WebGL rendering."""
    parts_json: list[dict[str, Any]] = []
    textures_map: dict[str, str] = {}
    tex_path_to_id: dict[str, str] = {}

    def _register_texture(mat_path: str | None) -> tuple[str | None, str | None]:
        if not mat_path:
            return None, None
        p = Path(mat_path)
        if not p.is_file():
            return None, None
        key = str(p.resolve())
        tid = tex_path_to_id.get(key)
        if tid is None:
            tid = f"tex_{len(tex_path_to_id)}"
            tex_path_to_id[key] = tid
            mime = _image_mime_type(p)
            b64 = base64.b64encode(p.read_bytes()).decode("ascii")
            textures_map[tid] = f"data:{mime};base64,{b64}"
        return tid, p.name

    for part in mesh.parts:
        vertices_out: list[float] = []
        normals_out: list[float] = []
        uvs_out: list[float] = []
        indices_out: list[int] = []
        bounds = part_bounds(part)
        # Use flat per-triangle vertices so boxes/pyramids keep razor-sharp shading & UVs
        v_cursor = 0
        verts = part.vertices
        for face in part.faces:
            for i0, i1, i2 in triangulate_face(face):
                v0, v1, v2 = verts[i0], verts[i1], verts[i2]
                nx, ny, nz = triangle_normal(v0, v1, v2)
                uv0, uv1, uv2 = compute_triangle_uvs(part, v0, v1, v2, (nx, ny, nz), bounds)
                for (vx, vy, vz), (u, tv) in ((v0, uv0), (v1, uv1), (v2, uv2)):
                    vertices_out.extend((round(vx, 5), round(vy, 5), round(vz, 5)))
                    normals_out.extend((round(nx, 5), round(ny, 5), round(nz, 5)))
                    uvs_out.extend((round(u, 5), round(tv, 5)))
                indices_out.extend((v_cursor, v_cursor + 1, v_cursor + 2))
                v_cursor += 3
        mat_id, mat_name = _register_texture(part.material)
        if part.color is not None:
            color = [round(c, 4) for c in part.color]
        elif mat_id is not None:
            color = [1.0, 1.0, 1.0]  # Neutral white tint so texture colors stay true
        else:
            color = [0.78, 0.82, 0.88]
        parts_json.append({
            "name": part.name,
            "color": color,
            "hasColor": part.color is not None,
            "materialId": mat_id,
            "materialName": mat_name,
            "vertices": vertices_out,
            "normals": normals_out,
            "uvs": uvs_out,
            "indices": indices_out,
            "vertexCount": len(part.vertices),
            "faceCount": len(part.faces),
        })

    mn, mx = mesh.bounds()
    sz = mesh.size()
    return {
        "parts": parts_json,
        "textures": textures_map,
        "stats": {
            "parts": mesh.part_count,
            "vertices": mesh.vertex_count,
            "faces": mesh.face_count,
            "bounds": {"min": list(mn), "max": list(mx)},
            "size": [round(sz[0], 3), round(sz[1], 3), round(sz[2], 3)],
        },
    }


def _list_workspace_files(root: Path) -> dict[str, Any]:
    node_files: list[str] = []
    model_files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        rel_dir = Path(dirpath).relative_to(root)
        for fname in sorted(filenames):
            ext = Path(fname).suffix.lower()
            rel = str((rel_dir / fname) if str(rel_dir) != "." else Path(fname)).replace("\\", "/")
            if ext == ".node":
                node_files.append(rel)
            elif ext in MODEL_EXT_SET:
                model_files.append(rel)
    return {
        "root": str(root),
        "nodeFiles": node_files,
        "modelFiles": model_files,
    }


def _safe_resolve(root: Path, rel_path: str) -> Path | None:
    if not rel_path:
        return None
    resolved_root = root.resolve()
    candidate = (resolved_root / rel_path.replace("\\", "/")).resolve()
    try:
        candidate.relative_to(resolved_root)
    except ValueError:
        return None
    return candidate


def _browse_directories(target: str) -> dict[str, Any]:
    if not target.strip():
        if os.name == "nt":
            drives = [f"{d}:\\" for d in string.ascii_uppercase if Path(f"{d}:\\").exists()]
            return {"path": "", "parent": "", "directories": [{"name": d, "path": d} for d in drives]}
        target = "/"

    p = Path(target).expanduser()
    if not p.is_dir():
        raise FileNotFoundError(f"Directory not found: {p}")
    p = p.resolve()
    dirs: list[dict[str, str]] = []
    try:
        for entry in sorted(p.iterdir(), key=lambda e: e.name.lower()):
            if entry.is_dir() and not entry.name.startswith("."):
                dirs.append({"name": entry.name, "path": str(entry)})
    except PermissionError:
        pass

    parent = str(p.parent) if p.parent != p else ""
    return {"path": str(p), "parent": parent, "directories": dirs}


def _execute_node_code(
    source: str,
    workspace: Path,
    rel_path: str | None = None,
    *,
    save_exports: bool = False,
) -> tuple[bool, dict[str, Any]]:
    buf = io.StringIO()
    interp = Interpreter(base_dir=workspace, save_exports=save_exports)
    fname = str(workspace / rel_path) if rel_path else "<studio>"
    try:
        with redirect_stdout(buf):
            tokens = tokenize(source, filename=fname)
            program = parse(tokens, source=source)
            result = interp.execute(program, source=source, filename=fname)
    except NodeLangError as err:
        span = err.span
        return False, {
            "ok": False,
            "stdout": buf.getvalue(),
            "error": {
                "kind": err.kind,
                "message": err.message,
                "line": span.line if span else 1,
                "col": span.col if span else 1,
                "length": span.length if span else 1,
                "formatted": err.format_diagnostic(),
            },
        }
    except Exception as exc:
        return False, {
            "ok": False,
            "stdout": buf.getvalue(),
            "error": {
                "kind": type(exc).__name__,
                "message": str(exc),
                "line": 1,
                "col": 1,
                "length": 1,
                "formatted": str(exc),
            },
        }

    mesh: Mesh | None = result if isinstance(result, Mesh) else interp.last_mesh
    return True, {
        "ok": True,
        "stdout": buf.getvalue(),
        "mesh": mesh_to_viewer_json(mesh) if mesh is not None else None,
        "rawMesh": mesh,
        "exportedFiles": [str(p) for p in interp.exported_files],
    }


class StudioState:
    def __init__(self, workspace_dir: Path) -> None:
        self.lock = threading.Lock()
        self.workspace_dir = workspace_dir.resolve()


class StudioHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], workspace_dir: Path) -> None:
        self.state = StudioState(workspace_dir)
        super().__init__(server_address, StudioRequestHandler)


class StudioRequestHandler(BaseHTTPRequestHandler):
    server: StudioHTTPServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Keep console clean during normal usage
        return

    def _send_bytes(
        self,
        data: bytes,
        status: int = 200,
        content_type: str = "application/octet-stream",
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(body, status=status, content_type="application/json; charset=utf-8")

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        route = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if route == "/api/health":
            with self.server.state.lock:
                ws = str(self.server.state.workspace_dir)
            self._send_json({
                "ok": True,
                "name": "nodelang-studio",
                "version": __version__,
                "workspace": ws,
                "pid": os.getpid(),
            })
            return

        if route == "/api/formats":
            fmts = [
                {"key": f.key, "ext": f.extensions[0] if f.extensions else ".stl", "description": f.description}
                for f in EXPORT_FORMATS
            ]
            self._send_json({"export": fmts, "import": list(IMPORT_EXTENSIONS)})
            return

        if route == "/api/workspace":
            with self.server.state.lock:
                root = self.server.state.workspace_dir
            self._send_json(_list_workspace_files(root))
            return

        if route == "/api/browse":
            target = (qs.get("path") or [""])[0]
            try:
                self._send_json(_browse_directories(target))
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
            return

        if route == "/api/file":
            rel = (qs.get("path") or [""])[0]
            with self.server.state.lock:
                root = self.server.state.workspace_dir
            target = _safe_resolve(root, rel)
            if target is None:
                self._send_json({"error": "Access outside workspace is forbidden"}, status=HTTPStatus.FORBIDDEN)
                return
            if not target.is_file():
                self._send_json({"error": f"File not found: {rel}"}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json({
                "path": rel.replace("\\", "/"),
                "content": target.read_text(encoding="utf-8", errors="replace"),
            })
            return

        if route == "/api/model":
            rel = (qs.get("path") or [""])[0]
            with self.server.state.lock:
                root = self.server.state.workspace_dir
            target = _safe_resolve(root, rel)
            if target is None:
                self._send_json({"error": "Access outside workspace is forbidden"}, status=HTTPStatus.FORBIDDEN)
                return
            if not target.is_file():
                self._send_json({"error": f"Model not found: {rel}"}, status=HTTPStatus.NOT_FOUND)
                return
            try:
                mesh = load_mesh(target)
                self._send_json({"ok": True, "path": rel.replace("\\", "/"), "mesh": mesh_to_viewer_json(mesh)})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if route == "/logo.png":
            if REPO_LOGO.is_file():
                self._send_bytes(REPO_LOGO.read_bytes(), content_type="image/png")
            else:
                self._send_bytes(b"", status=HTTPStatus.NOT_FOUND)
            return

        if route == "/" or route == "/index.html":
            index = STUDIO_DIR / "index.html"
            if index.is_file():
                self._send_bytes(index.read_bytes(), content_type="text/html; charset=utf-8")
            else:
                self._send_json({"error": "Studio UI missing"}, status=HTTPStatus.NOT_FOUND)
            return

        if route.startswith("/assets/"):
            rel_asset = route[len("/assets/") :]
            target = _safe_resolve(STUDIO_DIR, rel_asset)
            if target is None or not target.is_file():
                self._send_bytes(b"Not found", status=HTTPStatus.NOT_FOUND, content_type="text/plain")
                return
            ctype, _ = mimetypes.guess_type(str(target))
            if target.suffix == ".js":
                ctype = "application/javascript; charset=utf-8"
            elif target.suffix == ".css":
                ctype = "text/css; charset=utf-8"
            self._send_bytes(target.read_bytes(), content_type=ctype or "application/octet-stream")
            return

        self._send_json({"error": f"Not found: {route}"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        route = parsed.path
        try:
            body = self._read_json()
        except Exception as exc:
            self._send_json({"error": f"Invalid JSON body: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            return

        if route == "/api/shutdown":
            self._send_json({"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return

        if route == "/api/workspace":
            raw_path = str(body.get("path", "")).strip()
            p = Path(raw_path).expanduser()
            if not raw_path or not p.is_dir():
                self._send_json({"error": f"Invalid workspace folder: {raw_path}"}, status=HTTPStatus.BAD_REQUEST)
                return
            with self.server.state.lock:
                self.server.state.workspace_dir = p.resolve()
                root = self.server.state.workspace_dir
            self._send_json(_list_workspace_files(root))
            return

        if route == "/api/file":
            rel = str(body.get("path", "")).strip()
            content = str(body.get("content", ""))
            with self.server.state.lock:
                root = self.server.state.workspace_dir
            target = _safe_resolve(root, rel)
            if target is None:
                self._send_json({"error": "Access outside workspace is forbidden"}, status=HTTPStatus.FORBIDDEN)
                return
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline="\n")
            self._send_json({"ok": True, "path": rel.replace("\\", "/")})
            return

        if route == "/api/run":
            content = str(body.get("content", ""))
            rel_path = body.get("path")
            save_exports = bool(body.get("saveExports", False))
            with self.server.state.lock:
                root = self.server.state.workspace_dir
            ok, res = _execute_node_code(
                content,
                root,
                rel_path=str(rel_path) if rel_path else None,
                save_exports=save_exports,
            )
            res.pop("rawMesh", None)
            self._send_json(res, status=HTTPStatus.OK if ok else HTTPStatus.OK)
            return

        if route == "/api/compile-3d":
            import tempfile

            with self.server.state.lock:
                root = self.server.state.workspace_dir

            model_path = body.get("modelPath")
            saved_asset: str | None = None
            if model_path:
                rel_clean = str(model_path).strip().replace("\\", "/")
                target = _safe_resolve(root, rel_clean)
                if target is None:
                    self._send_json({"ok": False, "error": "Access outside workspace is forbidden"}, status=HTTPStatus.FORBIDDEN)
                    return
                if not target.is_file():
                    self._send_json({"ok": False, "error": f"Model not found: {rel_clean}"}, status=HTTPStatus.NOT_FOUND)
                    return
                try:
                    mesh = load_mesh(target)
                    code, summary = decompile_mesh_to_nodelang(
                        mesh,
                        source_label=target.name,
                        source_rel_path=rel_clean,
                    )
                except Exception as exc:
                    self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                    return
                suggested = f"{target.stem}.node"
                self._send_json({
                    "ok": True,
                    "code": code,
                    "suggestedName": suggested,
                    "summary": summary,
                    "savedAsset": saved_asset,
                })
                return

            filename_raw = str(body.get("filename", "")).strip()
            data_b64 = str(body.get("dataBase64", "")).strip()
            safe_name = Path(filename_raw).name
            if not safe_name or not data_b64:
                self._send_json({"ok": False, "error": "filename and dataBase64 are required"}, status=HTTPStatus.BAD_REQUEST)
                return
            ext = Path(safe_name).suffix.lower()
            if ext not in MODEL_EXT_SET:
                self._send_json(
                    {"ok": False, "error": f"Unsupported 3D format '{ext}'. Supported: {', '.join(IMPORT_EXTENSIONS)}"},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return
            try:
                raw_bytes = base64.b64decode(data_b64)
            except Exception as exc:
                self._send_json({"ok": False, "error": f"Invalid base64 payload: {exc}"}, status=HTTPStatus.BAD_REQUEST)
                return

            try:
                with tempfile.TemporaryDirectory() as tmp:
                    tmp_file = Path(tmp) / safe_name
                    tmp_file.write_bytes(raw_bytes)
                    mesh = load_mesh(tmp_file)
                code, summary = decompile_mesh_to_nodelang(mesh, source_label=safe_name, source_rel_path=None)
                if summary.get("needsSourceFile"):
                    imported_dir = root / "imported"
                    imported_dir.mkdir(parents=True, exist_ok=True)
                    dest = imported_dir / safe_name
                    dest.write_bytes(raw_bytes)
                    saved_asset = f"imported/{safe_name}"
                    code, summary = decompile_mesh_to_nodelang(
                        mesh,
                        source_label=safe_name,
                        source_rel_path=saved_asset,
                    )
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return

            self._send_json({
                "ok": True,
                "code": code,
                "suggestedName": f"{Path(safe_name).stem}.node",
                "summary": summary,
                "savedAsset": saved_asset,
            })
            return

        if route == "/api/export":
            content = str(body.get("content", ""))
            fmt_raw = str(body.get("format", "glb")).strip().lower().lstrip(".")
            name = Path(str(body.get("name", "model"))).stem or "model"
            with self.server.state.lock:
                root = self.server.state.workspace_dir

            if body.get("modelPath"):
                target = _safe_resolve(root, str(body["modelPath"]))
                if target is None or not target.is_file():
                    self._send_json({"error": "Model file not found"}, status=HTTPStatus.NOT_FOUND)
                    return
                mesh = load_mesh(target)
                name = target.stem
            else:
                ok, res = _execute_node_code(content, root, rel_path=body.get("path"), save_exports=False)
                if not ok:
                    self._send_json(res, status=HTTPStatus.BAD_REQUEST)
                    return
                mesh = res.get("rawMesh")
                if mesh is None:
                    self._send_json({"error": "Script did not produce a Mesh to export"}, status=HTTPStatus.BAD_REQUEST)
                    return

            spec = FORMAT_BY_KEY.get(fmt_raw) or EXTENSION_TO_FORMAT.get(f".{fmt_raw}")
            if spec is None:
                self._send_json({"error": f"Unsupported export format: {fmt_raw}"}, status=HTTPStatus.BAD_REQUEST)
                return

            payload = spec.exporter(mesh)
            data = payload if isinstance(payload, (bytes, bytearray)) else payload.encode("utf-8")
            ext = spec.extensions[0] if spec.extensions else ".stl"
            ctype = "application/octet-stream" if spec.is_binary else "text/plain; charset=utf-8"
            self._send_bytes(
                bytes(data),
                content_type=ctype,
                extra_headers={"Content-Disposition": f'attachment; filename="{name}{ext}"'},
            )
            return

        self._send_json({"error": f"Not found: {route}"}, status=HTTPStatus.NOT_FOUND)


def create_server(workspace_dir: Path | str, host: str = "127.0.0.1", port: int = 6969) -> StudioHTTPServer:
    """Create a configured StudioHTTPServer instance (supports port=0 for tests)."""
    return StudioHTTPServer((host, port), Path(workspace_dir))


def server_status(host: str = "127.0.0.1", port: int = 6969) -> int:
    try:
        with socket.create_connection((host, port), timeout=1.0):
            print(f"NodeLang Studio is running at http://{host}:{port}")
            return 0
    except OSError:
        print(f"NodeLang Studio is not running on {host}:{port}")
        return 1


def stop_studio_server(host: str = "127.0.0.1", port: int = 6969) -> int:
    import urllib.request

    try:
        req = urllib.request.Request(f"http://{host}:{port}/api/shutdown", method="POST", data=b"{}")
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            if resp.status == 200:
                print(f"Stopped NodeLang Studio on http://{host}:{port}")
                return 0
    except Exception:
        print(f"No running NodeLang Studio server found at http://{host}:{port}")
        return 1
    return 0


def restart_studio_server(
    workspace_dir: Path | str | None = None,
    host: str = "127.0.0.1",
    port: int = 6969,
    open_browser: bool = True,
) -> int:
    import time

    stop_studio_server(host=host, port=port)
    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.25):
                time.sleep(0.15)
        except OSError:
            break
    return start_studio_server(workspace_dir=workspace_dir, host=host, port=port, open_browser=open_browser)


def is_termux() -> bool:
    """Return True when running inside Termux on Android."""
    return bool(os.environ.get("TERMUX_VERSION")) or "com.termux" in os.environ.get("PREFIX", "")


def open_browser_url(url: str) -> bool:
    """Open URL safely across desktop OSes and Termux (via termux-open-url if available)."""
    if is_termux():
        opener = shutil.which("termux-open-url")
        if opener:
            try:
                subprocess.Popen(
                    [opener, url],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return True
            except OSError:
                return False
        return False
    try:
        return bool(webbrowser.open(url))
    except Exception:
        return False


def start_studio_server(
    workspace_dir: Path | str | None = None,
    host: str = "127.0.0.1",
    port: int = 6969,
    open_browser: bool = True,
) -> int:
    root = Path(workspace_dir) if workspace_dir is not None else Path.cwd()
    try:
        srv = create_server(root, host=host, port=port)
    except OSError as exc:
        print(f"Failed to bind http://{host}:{port}: {exc}", file=sys.stderr)
        return 1

    url = f"http://{host}:{srv.server_address[1]}"
    print(f"NodeLang 3D Studio v{__version__}")
    print(f"  Workspace : {root.resolve()}")
    print(f"  URL       : {url}")
    print("  Press Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.4, lambda: open_browser_url(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down NodeLang Studio...")
    finally:
        srv.server_close()
    return 0
