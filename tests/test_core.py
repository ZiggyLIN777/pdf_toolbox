from __future__ import annotations

import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pymupdf

from app.core.common import ToolError, parse_page_ranges
from app.core.compress import compress_pdf
from app.core.merge import merge_pdfs
from app.core.toword import pdf_to_word


def make_pdf(path, titles, with_image=False):
    doc = pymupdf.open()
    for index, title in enumerate(titles):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 72), title, fontsize=24)
        if with_image:
            rng = np.random.default_rng(index)
            arr = rng.integers(0, 255, (1600, 1200, 3), dtype=np.uint8)
            pix = pymupdf.Pixmap(pymupdf.csRGB, 1200, 1600, arr.tobytes(), False)
            page.insert_image(
                pymupdf.Rect(72, 120, 523, 760),
                stream=pix.tobytes("jpeg", jpg_quality=95),
            )
    doc.save(str(path), garbage=4, deflate=True)
    doc.close()
    return str(path)


def texts(path):
    doc = pymupdf.open(str(path))
    try:
        return [page.get_text().strip() for page in doc]
    finally:
        doc.close()


class PageRangeTests(unittest.TestCase):
    def test_full_range_when_empty(self):
        self.assertEqual(parse_page_ranges("", 3), [0, 1, 2])
        self.assertEqual(parse_page_ranges(None, 2), [0, 1])
        self.assertEqual(parse_page_ranges("all", 2), [0, 1])

    def test_single_and_ranges(self):
        self.assertEqual(parse_page_ranges("1-3,5", 5), [0, 1, 2, 4])
        self.assertEqual(parse_page_ranges("5-3", 5), [2, 3, 4])
        self.assertEqual(parse_page_ranges("2-", 4), [1, 2, 3])
        self.assertEqual(parse_page_ranges("-2", 4), [0, 1])
        self.assertEqual(parse_page_ranges("3，1 3", 4), [2, 0])

    def test_errors(self):
        with self.assertRaises(ToolError):
            parse_page_ranges("0", 3)
        with self.assertRaises(ToolError):
            parse_page_ranges("4", 3)
        with self.assertRaises(ToolError):
            parse_page_ranges("abc", 3)
        with self.assertRaises(ToolError):
            parse_page_ranges("1-", 0)


class TempDirTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()


class CompressTests(TempDirTestCase):
    def test_recommended_shrinks_image_pdf(self):
        src = make_pdf(self.dir / "doc.pdf", ["Page A", "Page B"], with_image=True)
        before = os.path.getsize(src)
        result = compress_pdf(src, "balanced")
        self.assertTrue(result["smaller"])
        self.assertLess(result["out_size"], before)
        self.assertTrue(Path(result["dst"]).name == "doc_compressed.pdf")
        self.assertEqual(texts(result["dst"]), ["Page A", "Page B"])

    def test_unique_output_names(self):
        src = make_pdf(self.dir / "doc.pdf", ["Page A"], with_image=True)
        first = compress_pdf(src, "strong")["dst"]
        second = compress_pdf(src, "strong")["dst"]
        self.assertNotEqual(first, second)
        self.assertTrue(second.endswith("doc_compressed(2).pdf"))

    def test_light_keeps_images(self):
        src = make_pdf(self.dir / "doc.pdf", ["Page A"], with_image=True)
        result = compress_pdf(src, "light")
        self.assertTrue(Path(result["dst"]).exists())
        self.assertEqual(texts(result["dst"]), ["Page A"])

    def test_no_gain_reports_unchanged(self):
        src = make_pdf(self.dir / "tiny.pdf", ["Hi"])
        before = os.path.getsize(src)
        result = compress_pdf(src, "balanced")
        if not result["smaller"]:
            self.assertIsNone(result["dst"])
            self.assertEqual(result["in_size"], before)
            self.assertEqual(result["out_size"], before)

    def test_errors(self):
        with self.assertRaises(ToolError):
            compress_pdf(self.dir / "missing.pdf", "balanced")
        bad = self.dir / "bad.pdf"
        bad.write_bytes(b"not a pdf")
        with self.assertRaises(ToolError):
            compress_pdf(bad, "balanced")
        src = make_pdf(self.dir / "doc.pdf", ["Page A"])
        with self.assertRaises(ToolError):
            compress_pdf(src, "nope")

    def test_password_protected(self):
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "secret")
        path = self.dir / "locked.pdf"
        doc.save(str(path), encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="1234", owner_pw="1234")
        doc.close()
        with self.assertRaises(ToolError):
            compress_pdf(path, "balanced")

    def test_progress_reaches_one(self):
        src = make_pdf(self.dir / "doc.pdf", ["Page A"], with_image=True)
        seen = []
        compress_pdf(src, "balanced", progress=lambda f, label: seen.append((f, label)))
        self.assertEqual(seen[-1][0], 1.0)
        self.assertEqual([f for f, _ in seen], sorted(f for f, _ in seen))


class MergeTests(TempDirTestCase):
    def test_merge_order_and_ranges(self):
        a = make_pdf(self.dir / "a.pdf", ["A1", "A2", "A3"])
        b = make_pdf(self.dir / "b.pdf", ["B1", "B2"])
        out = self.dir / "merged.pdf"
        result = merge_pdfs([{"path": a, "pages": "3,1"}, {"path": b}], out)
        self.assertEqual(result["pages"], 4)
        self.assertEqual(texts(out), ["A3", "A1", "B1", "B2"])

    def test_accepts_plain_paths(self):
        a = make_pdf(self.dir / "a.pdf", ["A1"])
        b = make_pdf(self.dir / "b.pdf", ["B1"])
        out = self.dir / "merged.pdf"
        merge_pdfs([a, b], out)
        self.assertEqual(texts(out), ["A1", "B1"])

    def test_errors(self):
        out = self.dir / "merged.pdf"
        with self.assertRaises(ToolError):
            merge_pdfs([], out)
        a = make_pdf(self.dir / "a.pdf", ["A1"])
        with self.assertRaises(ToolError):
            merge_pdfs([{"path": a, "pages": "9"}], out)
        with self.assertRaises(ToolError):
            merge_pdfs([a, self.dir / "missing.pdf"], out)
        self.assertFalse(out.exists())


class ToWordTests(TempDirTestCase):
    def test_converts_pdf_to_docx(self):
        src = make_pdf(self.dir / "doc.pdf", ["Hello World", "Second Page"])
        result = pdf_to_word(src)
        dst = Path(result["dst"])
        self.assertEqual(dst.name, "doc.docx")
        self.assertEqual(result["pages"], 2)
        self.assertTrue(zipfile.is_zipfile(dst))
        with zipfile.ZipFile(dst) as archive:
            xml = archive.read("word/document.xml").decode("utf-8")
        self.assertIn("Hello World", xml)

    def test_page_subset(self):
        src = make_pdf(self.dir / "doc.pdf", ["First", "Second", "Third"])
        result = pdf_to_word(src, "2")
        self.assertEqual(result["pages"], 1)
        with zipfile.ZipFile(result["dst"]) as archive:
            xml = archive.read("word/document.xml").decode("utf-8")
        self.assertIn("Second", xml)
        self.assertNotIn("First", xml)

    def test_errors(self):
        src = make_pdf(self.dir / "doc.pdf", ["Hello"])
        with self.assertRaises(ToolError):
            pdf_to_word(src, "7")
        with self.assertRaises(ToolError):
            pdf_to_word(self.dir / "missing.pdf")


if __name__ == "__main__":
    unittest.main()
