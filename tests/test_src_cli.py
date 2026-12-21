import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from nodelang.__main__ import main as cli_main
from nodelang.config import (
    DEFAULT_USER_CONFIG,
    SetupMenuApp,
    load_user_config,
    run_setup_wizard,
    save_user_config,
    sync_default_server_entry,
)
from nodelang.src_cli import SrcCliApp
from nodelang.src_control import ServerManager

REPO_ROOT = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class TestConfigAndSrcCli(unittest.TestCase):
    def test_config_roundtrip_and_setup_wizard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg_path = tmp_path / "config.json"
            srv_path = tmp_path / "servers.json"

            self.assertEqual(load_user_config(cfg_path)["port"], 6969)

            # Pressing Enter for every prompt keeps defaults
            answers = iter(["", "", "", "", ""])
            out_lines: list[str] = []
            cfg_def = run_setup_wizard(
                config_path=cfg_path,
                servers_path=srv_path,
                install_shell=False,
                input_fn=lambda _: next(answers),
                print_fn=out_lines.append,
            )
            self.assertEqual(cfg_def["port"], DEFAULT_USER_CONFIG["port"])
            self.assertEqual(cfg_def["host"], "127.0.0.1")
            self.assertTrue(cfg_def["open_browser"])
            self.assertEqual(cfg_def["default_export_format"], "glb")
            self.assertNotIn(b"\r", cfg_path.read_bytes())

            srv_doc = json.loads(srv_path.read_text(encoding="utf-8"))
            self.assertEqual(srv_doc["servers"][0]["port"], 6969)

            # Custom values override defaults (and retry invalid port)
            answers2 = iter(["99999", "8088", "0.0.0.0", "n", ".obj", str(tmp_path)])
            cfg_custom = run_setup_wizard(
                config_path=cfg_path,
                servers_path=srv_path,
                install_shell=False,
                input_fn=lambda _: next(answers2),
                print_fn=lambda _: None,
            )
            self.assertEqual(cfg_custom["port"], 8088)
            self.assertEqual(cfg_custom["host"], "0.0.0.0")
            self.assertFalse(cfg_custom["open_browser"])
            self.assertEqual(cfg_custom["default_export_format"], "obj")
            self.assertEqual(cfg_custom["workspace"], str(tmp_path))

            reloaded = load_user_config(cfg_path)
            self.assertEqual(reloaded["port"], 8088)

            # save_user_config + sync_default_server_entry keep servers.json aligned
            save_user_config({**reloaded, "port": 7001}, cfg_path)
            sync_default_server_entry(load_user_config(cfg_path), srv_path)
            srv_doc2 = json.loads(srv_path.read_text(encoding="utf-8"))
            self.assertEqual(srv_doc2["servers"][0]["port"], 7001)

    def test_src_cli_arrow_navigation_and_server_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg_path = tmp_path / "servers.json"
            port = _free_port()
            srv_script = tmp_path / "srv.py"
            srv_script.write_text(
                "import socket, sys, threading\n"
                "s = socket.socket()\n"
                "s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)\n"
                f"s.bind(('127.0.0.1', {port}))\n"
                "s.listen(8)\n"
                "while True:\n"
                "    c, _ = s.accept()\n"
                "    c.close()\n",
                encoding="utf-8",
            )

            mgr = ServerManager(config_path=cfg_path)
            custom = mgr.add_server(
                "MiniTCP",
                "127.0.0.1",
                port,
                str(tmp_path),
                server_type="custom",
                start_command=f'"{sys.executable}" "{srv_script}"',
            )
            app = SrcCliApp(mgr)

            # Initial frame renders both servers & legend
            frame = app.render(use_color=False)
            self.assertIn("NodeLang", frame)
            self.assertIn("MiniTCP", frame)
            self.assertIn(str(port), frame)
            self.assertIn("Arrows: Navigate", frame)

            # Move Down to MiniTCP row (row 1), Enter -> Start
            app.handle_key("DOWN")
            self.assertEqual(app.selected_row, 1)
            self.assertEqual(app.selected_col, 0)
            app.handle_key("ENTER")
            try:
                self.assertTrue(mgr.statuses[custom.id].running)
                running_frame = app.render(use_color=False)
                self.assertIn("[RUNNING]", running_frame)
                self.assertIn("> Stop <", running_frame)

                # Right -> Restart, Enter
                app.handle_key("RIGHT")
                self.assertEqual(app.selected_col, 1)
                app.handle_key("ENTER")
                self.assertTrue(mgr.statuses[custom.id].running)

                # Left -> Stop, Enter
                app.handle_key("LEFT")
                self.assertEqual(app.selected_col, 0)
                app.handle_key("ENTER")
                self.assertFalse(mgr.statuses[custom.id].running)
            finally:
                mgr.stop_server(custom.id)

            # Move Down to Global row (row 2), Right to Quit (col 3), Enter -> exits
            app.handle_key("DOWN")
            self.assertEqual(app.selected_row, 2)
            app.handle_key("RIGHT")  # Refresh
            app.handle_key("ENTER")
            self.assertTrue(app.running)
            app.handle_key("RIGHT")  # Stop All
            app.handle_key("RIGHT")  # Quit
            app.handle_key("ENTER")
            self.assertFalse(app.running)

    def test_setup_menu_orange_banner_and_arrows(self) -> None:
        app = SetupMenuApp(dict(DEFAULT_USER_CONFIG))
        colored = app.render(use_color=True)
        # Uses orange ANSI 256-color (208/214/202), never green (32/42)
        self.assertIn("38;5;208", colored)
        self.assertIn("// SETUP //", colored)
        self.assertNotIn("[1;32m", colored)

        # Navigate down to Bind Host (row 1), Right toggles 0.0.0.0
        app.handle_key("DOWN")
        self.assertEqual(app.cursor, 1)
        app.handle_key("RIGHT")
        self.assertEqual(app.cfg["host"], "0.0.0.0")

        # Navigate down to Auto-open Browser (row 2), Enter toggles OFF
        app.handle_key("DOWN")
        app.handle_key("ENTER")
        self.assertFalse(app.cfg["open_browser"])

        # Navigate down to Default Export Format (row 3), Right cycles to obj
        app.handle_key("DOWN")
        app.handle_key("RIGHT")
        self.assertEqual(app.cfg["default_export_format"], "obj")

        # Jump to Save & Apply (row 6), Enter saves
        app.handle_key("DOWN")  # row 4 Workspace
        app.handle_key("DOWN")  # row 5 Wrapper
        app.handle_key("ENTER")  # toggle wrapper NO
        self.assertFalse(app.install_shell)
        app.handle_key("DOWN")  # row 6 Save & Apply
        res = app.handle_key("ENTER")
        self.assertEqual(res, "SAVE")
        self.assertTrue(app.saved)
        self.assertTrue(app.done)

    def test_src_cli_compact_mode_for_narrow_termux_screen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = ServerManager(config_path=Path(tmp) / "servers.json")
            app = SrcCliApp(mgr)
            compact = app.render(width=54, use_color=False)
            self.assertIn("NodeLang", compact)
            self.assertIn(">Start<", compact)
            self.assertIn("[STOP]", compact)
            for line in compact.splitlines():
                self.assertLessEqual(len(line), 54, f"Line exceeded narrow width: {line!r}")

    def test_src_cli_once_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "servers.json"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(["src-cli", "--once", "--config", str(cfg_path)])
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn("Server Resource Control (SRC-CLI)", out)
            self.assertIn("6969", out)

    def test_postinstall_interactive_defaults_and_custom_port(self) -> None:
        node_bin = shutil.which("node.exe") or shutil.which("node") or "node"
        script = REPO_ROOT / "scripts" / "postinstall.js"
        with tempfile.TemporaryDirectory() as tmp:
            home_def = Path(tmp) / "def_home"
            env_def = {**os.environ, "NODELANG_HOME": str(home_def)}
            proc_def = subprocess.run(
                [node_bin, str(script), "--interactive"],
                input="\n\n\n\n\nn\n",
                text=True,
                capture_output=True,
                env=env_def,
                check=False,
            )
            self.assertEqual(proc_def.returncode, 0, msg=proc_def.stderr + proc_def.stdout)
            saved_def = json.loads((home_def / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(saved_def["port"], 6969)
            self.assertEqual(saved_def["host"], "127.0.0.1")

            home_cus = Path(tmp) / "cus_home"
            env_cus = {**os.environ, "NODELANG_HOME": str(home_cus)}
            proc_cus = subprocess.run(
                [node_bin, str(script), "--interactive"],
                input="7878\n0.0.0.0\nn\nobj\n\nn\n",
                text=True,
                capture_output=True,
                env=env_cus,
                check=False,
            )
            self.assertEqual(proc_cus.returncode, 0, msg=proc_cus.stderr + proc_cus.stdout)
            saved_cus = json.loads((home_cus / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(saved_cus["port"], 7878)
            self.assertEqual(saved_cus["host"], "0.0.0.0")
            self.assertFalse(saved_cus["open_browser"])
            self.assertEqual(saved_cus["default_export_format"], "obj")
            saved_srv = json.loads((home_cus / "servers.json").read_text(encoding="utf-8"))
            self.assertEqual(saved_srv["servers"][0]["port"], 7878)


if __name__ == "__main__":
    unittest.main()
