from __future__ import annotations

from pathlib import Path

from .common import ProgressFn, ToolError, open_pdf, page_runs, parse_page_ranges, report, save_atomic


def merge_pdfs(items, dst, progress: ProgressFn = None) -> dict:
    if not items:
        raise ToolError("请至少添加一个 PDF 文件")
    import pymupdf

    out = pymupdf.open()
    sources = []
    total_pages = 0
    try:
        plan = []
        for item in items:
            path = item["path"] if isinstance(item, dict) else item
            spec = item.get("pages") if isinstance(item, dict) else None
            report(progress, 0.02, f"正在读取 {Path(path).name}…")
            doc = open_pdf(path)
            sources.append(doc)
            pages = parse_page_ranges(spec, doc.page_count)
            plan.append((doc, pages))
            total_pages += len(pages)

        done = 0
        for doc, pages in plan:
            for start, end in page_runs(pages):
                out.insert_pdf(doc, from_page=start, to_page=end)
                done += end - start + 1
                report(progress, 0.1 + 0.8 * done / total_pages, f"正在合并第 {done}/{total_pages} 页…")

        target = Path(dst)
        target.parent.mkdir(parents=True, exist_ok=True)
        report(progress, 0.95, "正在保存…")
        save_atomic(out, target, garbage=3, deflate=True)
    finally:
        out.close()
        for doc in sources:
            doc.close()
    report(progress, 1.0, "完成")
    return {"dst": str(target), "pages": total_pages, "files": len(items)}
