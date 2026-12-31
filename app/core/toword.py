from __future__ import annotations

import logging
import os
from pathlib import Path

from .common import ProgressFn, ToolError, open_pdf, parse_page_ranges, report, unique_file

logging.getLogger("pdf2docx").setLevel(logging.CRITICAL)


def pdf_to_word(src, pages_spec="", out_dir=None, progress: ProgressFn = None) -> dict:
    source = Path(src)
    report(progress, 0.05, "正在读取文件…")
    doc = open_pdf(src)
    try:
        page_count = doc.page_count
    finally:
        doc.close()

    pages = parse_page_ranges(pages_spec, page_count)
    if len(pages) == page_count and pages == list(range(page_count)):
        pages = None

    from pdf2docx import Converter

    folder = Path(out_dir) if out_dir else source.parent
    dst = unique_file(folder, source.stem + ".docx")
    tmp = dst.with_name(dst.stem + ".part.docx")
    report(progress, 0.15, "正在分析版面并转换,页数越多越慢…")
    converter = Converter(str(source))
    try:
        converter.convert(str(tmp), pages=pages)
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        raise ToolError(f"转换失败:{exc}") from exc
    finally:
        try:
            converter.close()
        except Exception:
            pass
    if not tmp.exists():
        raise ToolError("转换没有生成结果文件")
    os.replace(str(tmp), str(dst))
    report(progress, 1.0, "完成")
    return {
        "src": str(source),
        "dst": str(dst),
        "pages": len(pages) if pages else page_count,
    }
