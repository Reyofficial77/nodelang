import json
import socket
import tempfile
import unittest
import zipfile
from pathlib import Path

from nodelang.src_control import ServerManager, probe_health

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

            mgr = ServerManager(config_path=cfg_path)
            self.assertEqual(len(mgr.servers), 1)
            self.assertTrue(mgr.servers[0].is_default)
            self.assertEqual(mgr.servers[0].port, 6969)
            self.assertEqual(mgr.next_available_port(6969), 6970)

            added = mgr.add_server("Preview", "127.0.0.1", 6971, str(ws_dir))
            self.assertEqual(added.port, 6971)

            with self.assertRaises(ValueError):
                mgr.add_server("Duplicate", "127.0.0.1", 6971, str(ws_dir))

            with self.assertRaises(ValueError):
                mgr.add_server("BadPort", "127.0.0.1", 70000, str(ws_dir))

            updated = mgr.update_server(added.id, name="Preview Edited", port=6972)
            self.assertEqual(updated.name, "Preview Edited")
            self.assertEqual(updated.port, 6972)

            # Reload from JSON confirms persistence
            mgr2 = ServerManager(config_path=cfg_path)
            self.assertEqual(len(mgr2.servers), 2)
            reloaded = mgr2.get_server(added.id)
            self.assertIsNotNone(reloaded)
            assert reloaded is not None
            self.assertEqual(reloaded.name, "Preview Edited")
            self.assertEqual(reloaded.port, 6972)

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
            srv = mgr.add_server("Test Studio", "127.0.0.1", port, str(ws_dir))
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
            cfg_path = Path(tmp) / "servers.json"
            mgr = ServerManager(config_path=cfg_path)
            app = SRCApp(root, manager=mgr)
            root.update_idletasks()
            self.assertIn("Server Resource Control", root.title())
            self.assertEqual(len(app.cards_frame.winfo_children()), 1)
            app._closing = True
            if app._poll_job is not None:
                root.after_cancel(app._poll_job)
            root.destroy()


if __name__ == "__main__":
    unittest.main()
