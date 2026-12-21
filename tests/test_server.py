import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from nodelang.server import create_server


class TestStudioServer(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        (self.ws / "sample.node").write_text('cube(2):\n    color("#F5CD30")\n    name("box")\n', encoding="utf-8")
        self.server = create_server(self.ws, host="127.0.0.1", port=0)
        self.port = self.server.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def _get_json(self, path: str):
        with urllib.request.urlopen(f"{self.base}{path}", timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def _post_json(self, path: str, payload: dict):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_index_and_assets_served(self) -> None:
        with urllib.request.urlopen(f"{self.base}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("NodeLang 3D Studio", html)
            self.assertIn("viewport-fit=cover", html)
            self.assertIn('id="btnToggleSidebar"', html)
            self.assertIn('id="mobileNav"', html)

        with urllib.request.urlopen(f"{self.base}/assets/style.css", timeout=5) as resp:
            css = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("100dvh", css)
            self.assertIn("touch-action: none", css)
            self.assertIn("@media (max-width: 1024px)", css)
            self.assertIn("@media (max-width: 768px)", css)

        with urllib.request.urlopen(f"{self.base}/assets/viewer3d.js", timeout=5) as resp:
            js = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("NodeViewer3D", js)
            self.assertIn("touchstart", js)
            self.assertIn("ResizeObserver", js)

    def test_workspace_browse_run_export_and_security(self) -> None:
        st, ws = self._get_json("/api/workspace")
        self.assertEqual(st, 200)
        self.assertIn("sample.node", ws["nodeFiles"])

        st, br = self._get_json(f"/api/browse?path={urllib.request.quote(str(self.ws))}")
        self.assertEqual(st, 200)
        self.assertEqual(br["path"], str(self.ws.resolve()))

        # Run valid NodeLang script
        st, run_ok = self._post_json("/api/run", {"content": 'cube(2):\n    color("blue")\n'})
        self.assertEqual(st, 200)
        self.assertTrue(run_ok["ok"])
        self.assertEqual(run_ok["mesh"]["stats"]["parts"], 1)

        # Run invalid script returns structured diagnostic
        st, run_err = self._post_json("/api/run", {"content": "create x = @"})
        self.assertEqual(st, 200)
        self.assertFalse(run_err["ok"])
        self.assertEqual(run_err["error"]["kind"], "LexError")

        # Export GLB binary download
        req = urllib.request.Request(
            f"{self.base}/api/export",
            data=json.dumps({"content": "cube(2)", "format": "glb", "name": "demo"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            glb = resp.read()
            self.assertEqual(resp.status, 200)
            self.assertEqual(glb[:4], b"glTF")

        # Reject path traversal outside workspace
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(f"{self.base}/api/file?path=../../secret.txt", timeout=5)
        self.assertEqual(ctx.exception.code, 403)


if __name__ == "__main__":
    unittest.main()
