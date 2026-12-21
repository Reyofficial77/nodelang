import tempfile
import unittest
from pathlib import Path
from unittest import mock

from nodelang.geometry import export_obj, make_cube
from nodelang.shell_setup import (
    MARKER_END,
    MARKER_START,
    SUPPORTED_SHELLS,
    detect_shells,
    get_profile_path,
    install_to_file,
    render_hook,
    uninstall_from_file,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestShellSetup(unittest.TestCase):
    def test_render_hook_all_shells(self) -> None:
        for shell in SUPPORTED_SHELLS:
            with self.subTest(shell=shell):
                hook = render_hook(shell)
                self.assertIn(MARKER_START, hook)
                self.assertIn(MARKER_END, hook)
                self.assertIn(".node", hook)
                self.assertIn("nodelang", hook)
                for subcmd in ("run", "tokens", "ast", "server", "start", "restart", "src", "src-cli", "setup", "migrate", "import"):
                    self.assertIn(subcmd, hook)
                self.assertIn(".ns", hook)
                self.assertIn("node-rust", hook)
                if shell in ("bash", "zsh", "fish"):
                    self.assertIn("command node", hook)
                else:
                    self.assertIn("CommandType Application", hook)
                    self.assertIn("cmd|bat|ps1", hook)

        with self.assertRaises(ValueError):
            render_hook("tcsh")

    def test_get_profile_paths_cross_platform(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertEqual(
                get_profile_path("zsh", home=home, platform="darwin"),
                home / ".zshrc",
            )
            self.assertEqual(
                get_profile_path("bash", home=home, platform="linux"),
                home / ".bashrc",
            )
            self.assertEqual(
                get_profile_path("fish", home=home, platform="linux"),
                home / ".config" / "fish" / "conf.d" / "nodelang.fish",
            )
            self.assertEqual(
                get_profile_path("pwsh", home=home, platform="win32"),
                home / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1",
            )
            self.assertEqual(
                get_profile_path("pwsh", home=home, platform="linux"),
                home / ".config" / "powershell" / "Microsoft.PowerShell_profile.ps1",
            )
            # macOS bash falls back to .bash_profile if present and .bashrc missing
            (home / ".bash_profile").write_text("# existing\n", encoding="utf-8")
            self.assertEqual(
                get_profile_path("bash", home=home, platform="darwin"),
                home / ".bash_profile",
            )

    def test_detect_shells_cross_platform(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertEqual(detect_shells(home=home, platform="darwin", env_shell="/bin/zsh"), ["zsh"])
            self.assertEqual(detect_shells(home=home, platform="linux", env_shell="/usr/bin/bash"), ["bash"])
            self.assertEqual(
                detect_shells(home=home, platform="linux", env_shell="/data/data/com.termux/files/usr/bin/bash"),
                ["bash"],
            )
            self.assertEqual(detect_shells(home=home, platform="linux", env_shell="/usr/bin/fish"), ["fish"])
            self.assertEqual(detect_shells(home=home, platform="darwin", env_shell=""), ["zsh"])
            self.assertEqual(detect_shells(home=home, platform="linux", env_shell=""), ["bash"])
            with mock.patch("nodelang.shell_setup.shutil.which", return_value=None):
                self.assertEqual(detect_shells(home=home, platform="win32"), ["powershell"])
            with mock.patch("nodelang.shell_setup.shutil.which", return_value="pwsh.exe"):
                self.assertEqual(detect_shells(home=home, platform="win32"), ["powershell", "pwsh"])

    def test_install_idempotent_and_uninstall_preserves_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "sub" / ".zshrc"
            block_v1 = render_hook("zsh")

            self.assertEqual(install_to_file(profile, block_v1), "created")
            self.assertEqual(install_to_file(profile, block_v1), "unchanged")

            # Uninstall from standalone file leaves it empty
            self.assertTrue(uninstall_from_file(profile))
            self.assertEqual(profile.read_text(encoding="utf-8"), "")
            self.assertFalse(uninstall_from_file(profile))

            # Append to existing user content, update, then uninstall cleanly
            existing = 'export PATH="$HOME/bin:$PATH"\n'
            profile.write_text(existing, encoding="utf-8", newline="\n")
            self.assertEqual(install_to_file(profile, block_v1), "updated")
            self.assertIn(existing.strip(), profile.read_text(encoding="utf-8"))
            self.assertEqual(install_to_file(profile, block_v1), "unchanged")

            self.assertTrue(uninstall_from_file(profile))
            self.assertEqual(profile.read_text(encoding="utf-8"), existing)

    def test_install_sh_uses_lf_line_endings(self) -> None:
        data = (REPO_ROOT / "install.sh").read_bytes()
        self.assertNotIn(b"\r", data, "install.sh must use LF (Unix) line endings only")

    def test_export_obj_uses_lf_line_endings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = export_obj(make_cube(1, 1, 1), Path(tmp) / "cube.obj")
            raw = out.read_bytes()
            self.assertNotIn(b"\r", raw, "exported .obj files must use LF line endings")
            self.assertIn(b"\n", raw)


if __name__ == "__main__":
    unittest.main()
