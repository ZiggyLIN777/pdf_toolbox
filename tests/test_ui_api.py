from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pymupdf

from app.main import Api


class FakeWindow:
    def __init__(self):
        self.scripts = []

    def evaluate_js(self, code):
        self.scripts.append(code)


class NativeDropTests(unittest.TestCase):
    def test_forwards_valid_paths(self):
        api = Api()
        api.window = FakeWindow()
        api.on_native_drop({
            "type": "drop",
            "dataTransfer": {
                "files": [
                    {"name": "a.pdf", "pywebviewFullPath": "C:\\docs\\a.pdf"},
                    {"name": "b.pdf"},
                ]
            },
        })
        self.assertEqual(len(api.window.scripts), 1)
        script = api.window.scripts[0]
        self.assertTrue(script.startswith("window.onNativeDrop(") and script.endswith(")"))
        payload = json.loads(script[len("window.onNativeDrop("):-1])
        self.assertEqual(payload, ["C:\\docs\\a.pdf"])

    def test_escapes_quotes_into_js_string(self):
        api = Api()
        api.window = FakeWindow()
        api.on_native_drop({
            "type": "drop",
            "dataTransfer": {"files": [{"name": "x", "pywebviewFullPath": 'C:\\a"b\\x.pdf'}]},
        })
        payload = json.loads(api.window.scripts[0][len("window.onNativeDrop("):-1])
        self.assertEqual(payload, ['C:\\a"b\\x.pdf'])

    def test_ignores_events_without_paths(self):
        api = Api()
        api.window = FakeWindow()
        api.on_native_drop({"type": "drop", "dataTransfer": {"files": []}})
        api.on_native_drop({})
        api.on_native_drop(None)
        self.assertEqual(api.window.scripts, [])

    def test_missing_window_is_safe(self):
        api = Api()
        api.on_native_drop({"dataTransfer": {"files": [{"pywebviewFullPath": "C:\\a.pdf"}]}})


class ApiCoreTests(unittest.TestCase):
    def test_compress_through_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "doc.pdf"
            doc = pymupdf.open()
            doc.new_page().insert_text((72, 72), "hello")
            doc.save(str(src))
            doc.close()
            api = Api()
            api.window = FakeWindow()
            res = api.compress([str(src)], "balanced")
            self.assertTrue(res["ok"])
            self.assertEqual(len(res["results"]), 1)
            self.assertEqual(res["results"][0]["src"], str(src))
            self.assertEqual(api.get_progress()["value"], 1.0)


if __name__ == "__main__":
    unittest.main()
