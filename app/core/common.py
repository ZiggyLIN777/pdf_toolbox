from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable, List, Optional


class ToolError(Exception):
    pass


ProgressFn = Optional[Callable[[float, str], None]]


def report(progress: ProgressFn, fraction: float, label: str) -> None:
    if progress is not None:
        progress(max(0.0, min(1.0, fraction)), label)


def open_pdf(path):
    import pymupdf

    source = Path(path)
    if not source.is_file():
        raise ToolError(f"找不到文件:{source}")
    try:
        doc = pymupdf.open(str(source))
    except Exception as exc:
        raise ToolError(f"无法打开 PDF({source.name}):{exc}") from exc
    if doc.needs_pass and not doc.authenticate(""):
        doc.close()
        raise ToolError(f"文件有密码保护,无法处理:{source.name}")
    if doc.page_count == 0:
        doc.close()
        raise ToolError(f"PDF 里没有任何页面:{source.name}")
    return doc


def unique_file(folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    stem, suffix = Path(name).stem, Path(name).suffix
    candidate = folder / name
    counter = 2
    while candidate.exists():
        candidate = folder / f"{stem}({counter}){suffix}"
        counter += 1
    return candidate


def unique_output(src, suffix: str, out_dir=None) -> Path:
    source = Path(src)
    folder = Path(out_dir) if out_dir else source.parent
    return unique_file(folder, f"{source.stem}{suffix}{source.suffix}")


def save_atomic(doc, dst, **kwargs) -> None:
    target = Path(dst)
    tmp = target.with_name(target.name + ".part")
    try:
        doc.save(str(tmp), **kwargs)
        os.replace(str(tmp), str(target))
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def parse_page_ranges(spec, page_count: int) -> List[int]:
    if spec is None:
        return list(range(page_count))
    if isinstance(spec, (list, tuple)):
        tokens = [str(item) for item in spec]
    else:
        text = str(spec).strip()
        if not text or text.lower() == "all":
            return list(range(page_count))
        tokens = re.split(r"[,，\s]+", text)
    pages: List[int] = []
    seen = set()
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        match = re.fullmatch(r"(\d+)?\s*[-~—–]\s*(\d+)?", token)
        if match:
            start = int(match.group(1)) if match.group(1) else 1
            end = int(match.group(2)) if match.group(2) else page_count
        elif token.isdigit():
            start = end = int(token)
        else:
            raise ToolError(f"页码范围写法不对:“{token}”,示例:1-3,5,7-")
        if start < 1 or end < 1 or start > page_count or end > page_count:
            raise ToolError(f"页码 {token} 超出范围(共 {page_count} 页)")
        if start > end:
            start, end = end, start
        for number in range(start, end + 1):
            index = number - 1
            if index not in seen:
                seen.add(index)
                pages.append(index)
    if not pages:
        raise ToolError("没有选到任何页面")
    return pages


def page_runs(indices: List[int]):
    run_start = prev = indices[0]
    for index in indices[1:]:
        if index == prev + 1:
            prev = index
            continue
        yield run_start, prev
        run_start = prev = index
    yield run_start, prev
