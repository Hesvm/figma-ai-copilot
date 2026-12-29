import base64
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "bridge"))

import bridge_daemon as bd  # noqa: E402


TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class BridgeDaemonUnitTests(unittest.TestCase):
    def test_extract_code_and_message(self):
        raw = "Updated layout.\n```javascript\nconst f = figma.createFrame();\nreturn f.id;\n```"
        msg, code = bd.extract_code_and_message(raw)
        self.assertEqual(msg, "Updated layout.")
        self.assertIn("figma.createFrame()", code)

    def test_clean_reply_text_strips_html_wrappers(self):
        cleaned = bd.clean_reply_text("<div><b>Done</b><br/>Use <code>Auto Layout</code></div>")
        self.assertIn("**Done**", cleaned)
        self.assertIn("`Auto Layout`", cleaned)
        self.assertNotIn("<div>", cleaned)

    def test_allowed_cors_origins(self):
        self.assertTrue(bd._is_allowed_cors_origin(""))
        self.assertTrue(bd._is_allowed_cors_origin("null"))
        self.assertTrue(bd._is_allowed_cors_origin("http://localhost:8765"))
        self.assertTrue(bd._is_allowed_cors_origin("http://127.0.0.1:9444"))
        self.assertTrue(bd._is_allowed_cors_origin("https://www.figma.com"))
        self.assertFalse(bd._is_allowed_cors_origin("https://evil.example.com"))
        self.assertFalse(bd._is_allowed_cors_origin("http://localhost.evil.com"))

    def test_ssrf_blocks_loopback_and_private_ips(self):
        self.assertFalse(bd._is_public_hostname("127.0.0.1"))
        self.assertFalse(bd._is_public_hostname("localhost"))
        self.assertFalse(bd._is_public_hostname("10.0.0.1"))
        self.assertFalse(bd._is_public_hostname("192.168.1.1"))
        self.assertFalse(bd._is_public_hostname("169.254.169.254"))
        self.assertFalse(bd._is_public_hostname(""))

    def test_image_path_policy_blocks_sensitive_directories(self):
        home = os.path.realpath(os.path.expanduser("~"))
        self.assertTrue(bd._is_allowed_image_path(os.path.join(home, "Desktop", "demo.png")))
        self.assertTrue(bd._is_allowed_image_path("/tmp/sample.jpg"))
        self.assertFalse(bd._is_allowed_image_path(os.path.join(home, ".ssh", "id_ed25519")))
        self.assertFalse(bd._is_allowed_image_path(os.path.join(home, ".aws", "credentials")))
        self.assertFalse(bd._is_allowed_image_path("/etc/passwd"))

    def test_detect_image_mime_magic_bytes(self):
        self.assertEqual(bd._detect_image_mime(TINY_PNG, "pic.png"), "image/png")
        self.assertEqual(bd._detect_image_mime(b"\xff\xd8\xff\xe0" + b"\x00" * 16, "x.jpg"), "image/jpeg")
        self.assertEqual(bd._detect_image_mime(b"RIFF\x00\x00\x00\x00WEBP", "x.webp"), "image/webp")
        self.assertIsNone(bd._detect_image_mime(b"hello plain text", "notes.txt"))

    def test_format_design_tokens_prompt(self):
        self.assertEqual(bd.format_design_tokens_prompt(None), "")
        self.assertEqual(bd.format_design_tokens_prompt({}), "")
        block = bd.format_design_tokens_prompt({
            "colors": [{"name": "brand/primary", "hex": "#4f46e5"}],
            "numbers": [{"name": "radius/card", "value": 16}],
            "textStyles": [{"name": "Heading/H1", "family": "Inter", "style": "Bold", "size": 28}],
        })
        self.assertIn("brand/primary=#4f46e5", block)
        self.assertIn("radius/card=16", block)
        self.assertIn("Heading/H1 (Inter Bold 28px)", block)

    def test_load_claude_catalog_models(self):
        with tempfile.TemporaryDirectory() as td:
            sample = {
                "version": 2,
                "fetchedAt": 1798577978950,
                "catalog": {
                    "config": {
                        "models": [
                            {
                                "id": "claude-opus-5-6",
                                "name": "Opus 5.6",
                                "section": "main",
                                "thinking": {
                                    "effort_options": [
                                        {"id": "low", "name": "Low"},
                                        {"id": "medium", "name": "Medium"},
                                        {"id": "xhigh", "name": "Extra"},
                                    ]
                                },
                            },
                            {"id": "claude-opus-4-6", "name": "Opus 4.6", "section": "overflow"},
                            {"id": "claude-old", "name": "Old", "section": "main", "disabled": True},
                        ]
                    }
                },
            }
            with open(os.path.join(td, "sample-ccd.json"), "w", encoding="utf-8") as f:
                json.dump(sample, f)
            models = bd._load_claude_catalog_models(td)
            self.assertEqual(len(models), 3)
            self.assertEqual(models[0]["id"], "claude-opus-5-6::low")
            self.assertEqual(models[2]["id"], "claude-opus-5-6::xhigh")
            self.assertEqual(models[2]["label"], "Claude Opus 5.6 (CLI) (Extra)")

    def test_load_codex_catalog_models(self):
        with tempfile.TemporaryDirectory() as td:
            sample = {
                "models": [
                    {
                        "slug": "gpt-5.4",
                        "display_name": "GPT-5.4",
                        "visibility": "list",
                        "supported_reasoning_levels": [
                            {"effort": "low"},
                            {"effort": "medium"},
                            {"effort": "high"},
                            {"effort": "xhigh"},
                        ],
                    },
                    {"slug": "internal-hidden", "display_name": "Hidden", "visibility": "hide"},
                ]
            }
            with open(os.path.join(td, "models_cache.json"), "w", encoding="utf-8") as f:
                json.dump(sample, f)
            with open(os.path.join(td, "config.toml"), "w", encoding="utf-8") as f:
                f.write('model = "gpt-5.4-codex"\n')
            models = bd._load_codex_catalog_models(td)
            ids = [m["id"] for m in models]
            self.assertIn("gpt-5.4::xhigh", ids)
            self.assertIn("gpt-5.4-codex", ids)
            self.assertFalse(any("internal-hidden" in i for i in ids))
            xhigh = next(m for m in models if m["id"] == "gpt-5.4::xhigh")
            self.assertEqual(xhigh["label"], "GPT-5.4 (Codex) (Extra)")

    def test_cross_platform_path_and_job_pruning(self):
        env = bd._build_cli_env()
        self.assertIn(os.pathsep, env["PATH"])
        with bd.JOB_LOCK:
            orig_jobs = dict(bd.JOBS)
            bd.JOBS.clear()
            for i in range(15):
                bd.JOBS[str(i)] = {"status": "done", "started_at": float(i)}
            bd.JOBS["live"] = {"status": "running", "started_at": 1.0}
        try:
            bd._prune_old_jobs_and_tmp(max_jobs=5, tmp_ttl_seconds=999999)
            with bd.JOB_LOCK:
                self.assertIn("live", bd.JOBS)
                self.assertLessEqual(len(bd.JOBS), 5)
        finally:
            with bd.JOB_LOCK:
                bd.JOBS.clear()
                bd.JOBS.update(orig_jobs)


class BridgeDaemonHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), bd.BridgeHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _req(self, path, headers=None, method="GET", data=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            headers=headers or {},
            method=method,
            data=data,
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as err:
            return err.code, dict(err.headers), err.read()

    def test_status_and_providers_endpoints(self):
        code, _, body = self._req("/status")
        self.assertEqual(code, 200)
        payload = json.loads(body.decode("utf-8"))
        self.assertEqual(payload["status"], "running")

        code, _, body = self._req("/providers")
        self.assertEqual(code, 200)
        provs = json.loads(body.decode("utf-8"))["providers"]
        ids = {p["id"] for p in provs}
        self.assertTrue({"antigravity", "claude", "cursor", "codex", "gemini", "ollama", "custom"}.issubset(ids))

    def test_cors_blocks_untrusted_origin_and_allows_figma_null_origin(self):
        code, _, _ = self._req("/status", headers={"Origin": "https://evil.example.com"})
        self.assertEqual(code, 403)

        code, headers, _ = self._req("/status", headers={"Origin": "null"})
        self.assertEqual(code, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "null")

    def test_image_proxy_serves_valid_local_png_and_rejects_disallowed_files(self):
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tf.write(TINY_PNG)
            png_path = tf.name
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tf_txt:
            tf_txt.write(b"not an image")
            txt_path = tf_txt.name
        try:
            code, headers, body = self._req("/image?path=" + urllib.parse.quote(png_path))
            self.assertEqual(code, 200)
            self.assertEqual(headers.get("Content-Type"), "image/png")
            self.assertEqual(body, TINY_PNG)

            code, _, _ = self._req("/image?path=" + urllib.parse.quote(txt_path))
            self.assertEqual(code, 415)

            code, _, _ = self._req("/image?path=" + urllib.parse.quote("/etc/passwd"))
            self.assertEqual(code, 403)

            code, _, _ = self._req("/image?url=" + urllib.parse.quote("http://127.0.0.1:9444/status"))
            self.assertEqual(code, 400)
        finally:
            os.unlink(png_path)
            os.unlink(txt_path)


if __name__ == "__main__":
    unittest.main()
