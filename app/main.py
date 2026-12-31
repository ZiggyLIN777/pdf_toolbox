from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))



from app.core.common import ToolError, unique_file
from app.core.compress import compress_pdf
from app.core.merge import merge_pdfs
from app.core.toword import pdf_to_word


def resource_path(relative: str) -> Path:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / relative
    return Path(__file__).resolve().parents[1] / relative


class Api:
    def __init__(self):
        self.window = None
        self._lock = threading.Lock()
        self._progress = {"value": 0.0, "label": ""}

    def _set_progress(self, value, label):
        with self._lock:
            self._progress = {"value": round(float(value), 3), "label": label}

    def get_progress(self):
        with self._lock:
            return dict(self._progress)

    def _pdf_args(self, paths):
        return [str(p) for p in (paths or []) if str(p).strip()]

    def on_native_drop(self, event):
        try:
            files = (event.get("dataTransfer") or {}).get("files") or []
            paths = [
                item.get("pywebviewFullPath")
                for item in files
                if isinstance(item, dict) and item.get("pywebviewFullPath")
            ]
            if paths and self.window is not None:
                payload = json.dumps(paths, ensure_ascii=False)
                self.window.evaluate_js(f"window.onNativeDrop({payload})")
        except Exception:
            pass

    def pick_pdfs(self, multiple=True):
        import webview

        try:
            result = self.window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=bool(multiple),
                file_types=("PDF 文件 (*.pdf)", "所有文件 (*.*)"),
            )
        except Exception as exc:
            return {"ok": False, "error": f"无法打开文件选择框:{exc}"}
        return {"ok": True, "paths": [str(p) for p in (result or [])]}

    def pick_folder(self):
        import webview

        try:
            result = self.window.create_file_dialog(webview.FOLDER_DIALOG)
        except Exception as exc:
            return {"ok": False, "error": f"无法打开文件夹选择框:{exc}"}
        return {"ok": True, "path": str(result[0]) if result else ""}

    def inspect(self, paths):
        import pymupdf

        items = []
        for raw in self._pdf_args(paths):
            path = Path(raw)
            entry = {"path": str(path), "name": path.name, "size": 0, "pages": 0, "error": ""}
            try:
                entry["size"] = path.stat().st_size
            except OSError:
                entry["error"] = "找不到文件"
                items.append(entry)
                continue
            try:
                doc = pymupdf.open(str(path))
                try:
                    if doc.needs_pass and not doc.authenticate(""):
                        entry["error"] = "有密码保护"
                    else:
                        entry["pages"] = doc.page_count
                finally:
                    doc.close()
            except Exception:
                entry["error"] = "无法打开"
            items.append(entry)
        return {"ok": True, "items": items}

    def compress(self, paths, level="balanced", out_dir=None):
        items = self._pdf_args(paths)
        results = []
        for index, raw in enumerate(items):
            path = Path(raw)
            self._set_progress(0, f"准备压缩 {path.name}…")

            def progress(fraction, label, _index=index):
                self._set_progress((_index + fraction) / max(1, len(items)), label)

            try:
                result = compress_pdf(raw, level, out_dir or None, progress)
                results.append({"ok": True, **result})
            except ToolError as exc:
                results.append({"ok": False, "src": raw, "error": str(exc)})
            except Exception as exc:
                results.append({"ok": False, "src": raw, "error": f"未知错误:{exc}"})
        self._set_progress(1.0, "完成")
        return {"ok": True, "results": results}

    def merge(self, items, out_dir=None):
        paths = []
        for item in items or []:
            if item.get("path"):
                entry = {"path": item["path"], "pages": item.get("pages") or ""}
                paths.append(entry)
        if not paths:
            return {"ok": False, "error": "请至少添加一个 PDF 文件"}
        try:
            first = Path(paths[0]["path"])
            folder = Path(out_dir) if out_dir else first.parent
            dst = unique_file(folder, first.stem + "_merged.pdf")
            self._set_progress(0, "准备合并…")
            result = merge_pdfs(paths, dst, self._set_progress)
            return {"ok": True, **result}
        except ToolError as exc:
            return {"ok": False, "error": str(exc)}
        except Exception as exc:
            return {"ok": False, "error": f"未知错误:{exc}"}
        finally:
            self._set_progress(1.0, "完成")

    def to_word(self, path, pages="", out_dir=None):
        if not path:
            return {"ok": False, "error": "请先选择一个 PDF 文件"}
        try:
            self._set_progress(0, "准备转换…")
            result = pdf_to_word(path, pages or "", out_dir or None, self._set_progress)
            self._set_progress(1.0, "完成")
            return {"ok": True, **result}
        except ToolError as exc:
            self._set_progress(1.0, "失败")
            return {"ok": False, "error": str(exc)}
        except Exception as exc:
            self._set_progress(1.0, "失败")
            return {"ok": False, "error": f"未知错误:{exc}"}

    def reveal(self, path):
        try:
            target = Path(path)
            if sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", str(target)])
            else:
                subprocess.Popen(["xdg-open", str(target.parent)])
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def open_path(self, path):
        try:
            if sys.platform == "win32":
                os.startfile(str(path))
            else:
                subprocess.Popen(["xdg-open", str(path)])
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}


def selftest() -> int:
    import tempfile

    import pymupdf

    from app.core import common

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        src = folder / "a.pdf"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "selftest")
        doc.save(str(src))
        doc.close()
        assert common.parse_page_ranges("1", 1) == [0]
        assert compress_pdf(str(src), "balanced")["src"] == str(src)
        dst = folder / "m.pdf"
        merge_pdfs([str(src), str(src)], dst)
        assert pymupdf.open(str(dst)).page_count == 2
        assert Path(pdf_to_word(str(src))["dst"]).exists()
    return 0


def show_error(message: str) -> None:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(0, message, "PDF 工具箱", 0x10)
    else:
        print(message, file=sys.stderr)


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()

    import webview

    api = Api()
    index = resource_path("web/index.html")
    if not index.exists():
        show_error(f"缺少界面文件:{index}")
        return 1
    window = webview.create_window(
        "PDF 工具箱",
        url=index.as_uri(),
        js_api=api,
        width=980,
        height=740,
        min_size=(760, 600),
        background_color="#f4f5f9",
    )
    api.window = window

    def register_drop_target():
        try:
            window.dom.document.events.drop += api.on_native_drop
        except Exception:
            pass

    window.events.loaded += register_drop_target
    try:
        webview.start(debug="--debug" in sys.argv)
    except Exception as exc:
        show_error(
            "无法启动窗口。Windows 10/11 需要 Microsoft Edge WebView2 运行时,"
            f"请安装后再试。\n\n{exc}"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
