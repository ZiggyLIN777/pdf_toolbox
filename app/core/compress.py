from __future__ import annotations

from pathlib import Path

from .common import ProgressFn, ToolError, open_pdf, report, save_atomic, unique_output

LEVELS = {
    "light": {"label": "轻度", "dpi": 0, "quality": 0, "hint": "只做无损清理,画质完全不变"},
    "balanced": {"label": "推荐", "dpi": 150, "quality": 78, "hint": "画质接近原文件,体积明显变小"},
    "strong": {"label": "高压缩", "dpi": 110, "quality": 62, "hint": "体积更小,放大看图片略模糊"},
    "extreme": {"label": "极限", "dpi": 85, "quality": 45, "hint": "体积最小,适合屏幕阅读或发送"},
}


def compress_pdf(src, level: str = "balanced", out_dir=None, progress: ProgressFn = None) -> dict:
    if level not in LEVELS:
        raise ToolError(f"未知的压缩档位:{level}")
    settings = LEVELS[level]
    source = Path(src)
    report(progress, 0.05, "正在读取文件…")
    doc = open_pdf(src)
    input_size = source.stat().st_size
    try:
        if settings["dpi"] > 0:
            report(progress, 0.15, "正在压缩图片…")
            doc.rewrite_images(
                dpi_threshold=settings["dpi"] + 1,
                dpi_target=settings["dpi"],
                quality=settings["quality"],
            )
        report(progress, 0.75, "正在精简字体和冗余数据…")
        try:
            doc.subset_fonts()
        except Exception:
            pass
        dst = unique_output(source, "_compressed", out_dir)
        report(progress, 0.85, "正在保存…")
        save_atomic(
            doc,
            dst,
            garbage=4,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
            clean=True,
        )
    finally:
        doc.close()

    output_size = dst.stat().st_size
    if output_size >= input_size:
        dst.unlink(missing_ok=True)
        report(progress, 1.0, "完成")
        return {
            "src": str(source),
            "dst": None,
            "in_size": input_size,
            "out_size": input_size,
            "smaller": False,
            "note": "压缩后体积没有变小,已保留原文件",
        }
    report(progress, 1.0, "完成")
    return {
        "src": str(source),
        "dst": str(dst),
        "in_size": input_size,
        "out_size": output_size,
        "smaller": True,
        "note": "",
    }
