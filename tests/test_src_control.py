import base64
import json
import socket
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

from nodelang.src_control import (
    REPO_LOGO,
    WIN_BG,
    WIN_RUNNING_BG,
    ServerManager,
    _resize_png_to_b64,
    probe_health,
    probe_tcp_port,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class TestServerResourceControl(unittest.TestCase):
    def test_figcraft_design_file_valid(self) -> None:
        fig_path = REPO_ROOT / "src" / "src.figcraft"
        self.assertTrue(fig_path.is_file(), "src/src.figcraft must exist")
        with zipfile.ZipFile(fig_path, "r") as z:
            names = z.namelist()
            self.assertIn("document.json", names)
            self.assertTrue(any(n.startswith("images/") for n in names), "embedded NodeLang logo must be preserved")
            doc = json.loads(z.read("document.json").decode("utf-8"))
            self.assertEqual(doc.get("format"), "figcraft")
            raw_text = json.dumps(doc)
            self.assertIn("Server Resource Control", raw_text)
            self.assertIn("Modules", raw_text)
            self.assertIn("PID(s)", raw_text)
            self.assertIn("Port(s)", raw_text)
            self.assertIn("Actions", raw_text)
            self.assertIn("Config", raw_text)
            self.assertIn("Quit", raw_text)
            self.assertIn("Vite", raw_text)
            self.assertIn("Node.js", raw_text)
            self.assertIn("Restart", raw_text)
            self.assertIn("Stop", raw_text)
            self.assertIn("Start", raw_text)
            self.assertIn("Add Server", raw_text)

    def test_manager_persistence_and_crud(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg_path = tmp_path / "servers.json"
            ws_dir = tmp_path / "ws"
            ws_dir.mkdir()
            logo_file = REPO_ROOT / "logo" / "node-lang.png"

            mgr = ServerManager(config_path=cfg_path)
            self.assertEqual(len(mgr.servers), 1)
            self.assertTrue(mgr.servers[0].is_default)
            self.assertEqual(mgr.servers[0].server_type, "nodelang")
            self.assertEqual(mgr.servers[0].port, 6969)
            self.assertEqual(mgr.next_available_port(6969), 6970)

            # Non-nodelang servers require start_command
            with self.assertRaises(ValueError):
                mgr.add_server("EmptyCmd", "127.0.0.1", 5173, str(ws_dir), server_type="vite", start_command="")

            added = mgr.add_server(
                "Vite Frontend",
                "127.0.0.1",
                5173,
                str(ws_dir),
                server_type="vite",
                start_command="npm run dev -- --port 5173",
                logo_path=str(logo_file),
            )
            self.assertEqual(added.port, 5173)
            self.assertEqual(added.server_type, "vite")
            self.assertEqual(added.monogram(), "VT")
            self.assertEqual(Path(added.logo_path), logo_file.resolve())

            with self.assertRaises(ValueError):
                mgr.add_server(
                    "Duplicate",
                    "127.0.0.1",
                    5173,
                    str(ws_dir),
                    server_type="nodejs",
                    start_command="node server.js",
                )

            with self.assertRaises(ValueError):
                mgr.add_server("BadPort", "127.0.0.1", 70000, str(ws_dir))

            updated = mgr.update_server(
                added.id,
                name="Node API",
                server_type="nodejs",
                port=3001,
                start_command="node api.js",
                logo_path="",
            )
            self.assertEqual(updated.name, "Node API")
            self.assertEqual(updated.port, 3001)
            self.assertEqual(updated.server_type, "nodejs")
            self.assertEqual(updated.monogram(), "JS")
            self.assertEqual(updated.logo_path, "")

            # Reload from JSON confirms persistence
            mgr2 = ServerManager(config_path=cfg_path)
            self.assertEqual(len(mgr2.servers), 2)
            reloaded = mgr2.get_server(added.id)
            self.assertIsNotNone(reloaded)
            assert reloaded is not None
            self.assertEqual(reloaded.name, "Node API")
            self.assertEqual(reloaded.start_command, "node api.js")
            self.assertEqual(reloaded.port, 3001)

            self.assertTrue(mgr2.remove_server(added.id))
            self.assertIsNone(mgr2.get_server(added.id))
            self.assertEqual(len(ServerManager(config_path=cfg_path).servers), 1)

    def test_start_restart_stop_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg_path = tmp_path / "servers.json"
            ws_dir = tmp_path / "ws"
            ws_dir.mkdir()
            port = _free_port()

            mgr = ServerManager(config_path=cfg_path)
            srv = mgr.add_server("Test Studio", "127.0.0.1", port, str(ws_dir), server_type="nodelang")
            try:
                ok_start, msg_start = mgr.start_server(srv.id, timeout=8.0)
                self.assertTrue(ok_start, msg_start)
                health1 = probe_health("127.0.0.1", port, timeout=1.0)
                self.assertIsNotNone(health1)
                assert health1 is not None
                self.assertTrue(health1["ok"])
                pid1 = health1.get("pid")
                self.assertIsInstance(pid1, int)
                self.assertTrue(mgr.statuses[srv.id].running)

                ok_restart, msg_restart = mgr.restart_server(srv.id, timeout=8.0)
                self.assertTrue(ok_restart, msg_restart)
                health2 = probe_health("127.0.0.1", port, timeout=1.0)
                self.assertIsNotNone(health2)
                assert health2 is not None
                self.assertTrue(health2["ok"])
                pid2 = health2.get("pid")
                self.assertIsInstance(pid2, int)
                self.assertNotEqual(pid1, pid2, "restart should spawn a fresh server process")

                ok_stop, msg_stop = mgr.stop_server(srv.id, timeout=5.0)
                self.assertTrue(ok_stop, msg_stop)
                self.assertIsNone(probe_health("127.0.0.1", port, timeout=0.5))
                self.assertFalse(mgr.statuses[srv.id].running)
            finally:
                mgr.stop_all()

    def test_custom_command_server_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg_path = tmp_path / "servers.json"
            ws_dir = tmp_path / "ws"
            ws_dir.mkdir()
            port = _free_port()
            cmd = f'"{sys.executable}" -m http.server {port} --bind 127.0.0.1'

            mgr = ServerManager(config_path=cfg_path)
            srv = mgr.add_server(
                "Custom HTTP",
                "127.0.0.1",
                port,
                str(ws_dir),
                server_type="custom",
                start_command=cmd,
            )
            try:
                ok_start, msg_start = mgr.start_server(srv.id, timeout=8.0)
                self.assertTrue(ok_start, msg_start)
                self.assertTrue(probe_tcp_port("127.0.0.1", port, timeout=1.0))
                pid1 = mgr.statuses[srv.id].pid
                self.assertIsInstance(pid1, int)

                ok_restart, msg_restart = mgr.restart_server(srv.id, timeout=8.0)
                self.assertTrue(ok_restart, msg_restart)
                self.assertTrue(probe_tcp_port("127.0.0.1", port, timeout=1.0))
                pid2 = mgr.statuses[srv.id].pid
                self.assertIsInstance(pid2, int)
                self.assertNotEqual(pid1, pid2)

                ok_stop, msg_stop = mgr.stop_server(srv.id, timeout=5.0)
                self.assertTrue(ok_stop, msg_stop)
                self.assertFalse(probe_tcp_port("127.0.0.1", port, timeout=0.4))
                self.assertFalse(mgr.statuses[srv.id].running)
            finally:
                mgr.stop_all()

    def test_png_box_downscaler_preserves_logo(self) -> None:
        b64 = _resize_png_to_b64(REPO_LOGO, 28)
        self.assertIsNotNone(b64)
        assert b64 is not None
        raw_png = base64.b64decode(b64)
        self.assertEqual(raw_png[:8], b"\x89PNG\r\n\x1a\n")
        w, h, bit_depth, color_type = struct.unpack(">IIBB", raw_png[16:26])
        self.assertEqual(max(w, h), 28)
        self.assertEqual(bit_depth, 8)
        self.assertEqual(color_type, 6)  # RGBA
        # Confirm image has non-transparent visible pixels (not dropped/blank)
        pos = 8
        idat = bytearray()
        while pos + 8 <= len(raw_png):
            ln, ct = struct.unpack(">I4s", raw_png[pos : pos + 8])
            if ct == b"IDAT":
                idat.extend(raw_png[pos + 8 : pos + 8 + ln])
            pos += 12 + ln
        scanlines = zlib.decompress(bytes(idat))
        opaque_pixels = 0
        stride = 1 + w * 4
        for y in range(h):
            base = y * stride + 1
            for x in range(w):
                if scanlines[base + x * 4 + 3] > 20:
                    opaque_pixels += 1
        self.assertGreater(opaque_pixels, 30, "downscaled logo must keep crisp visible pixels")

    def test_gui_instantiation_smoke(self) -> None:
        try:
            import tkinter as tk
            from nodelang.src_control import SRCApp
        except ImportError:
            self.skipTest("tkinter not available")
            return

        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"No display available: {exc}")
            return

        root.withdraw()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg_path = tmp_path / "servers.json"
            ws_dir = tmp_path / "ws"
            ws_dir.mkdir()
            mgr = ServerManager(config_path=cfg_path)
            mgr.add_server("Vite App", "127.0.0.1", 5173, str(ws_dir), server_type="vite", start_command="npm run dev")
            app = SRCApp(root, manager=mgr)
            root.update_idletasks()
            self.assertIn("Server Resource Control", root.title())
            self.assertEqual(root.cget("bg"), WIN_BG)
            self.assertEqual(len(app.cards_frame.winfo_children()), 2)

            # Verify zero-flicker: unchanged re-render keeps identical widget instances
            default_row = app._row_widgets["default"]["row"]
            app._render_rows()
            self.assertIs(app._row_widgets["default"]["row"], default_row)

            # Verify in-place status update keeps the exact same row frame
            st = mgr.statuses["default"]
            st.running = True
            st.pid = 4242
            st.state = "running"
            app._render_rows()
            self.assertIs(app._row_widgets["default"]["row"], default_row)
            self.assertEqual(app._row_widgets["default"]["module_lbl"].cget("bg"), WIN_RUNNING_BG)
            self.assertEqual(app._row_widgets["default"]["pid_lbl"].cget("text"), "4242")
            self.assertEqual(app._row_widgets["default"]["btn_toggle"].cget("text"), "Stop")

            app._closing = True
            if app._poll_job is not None:
                root.after_cancel(app._poll_job)
            root.destroy()


if __name__ == "__main__":
    unittest.main()
