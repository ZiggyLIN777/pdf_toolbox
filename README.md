# PDF 工具箱 / PDF Toolbox

一个本地运行的 Windows 桌面 PDF 小工具，包含**压缩 PDF**、**合并 PDF**、**PDF 转 Word** 三个功能。所有处理都在本机完成，文件不会上传到任何服务器。

A lightweight local Windows desktop toolbox for PDFs with three tools: **compress PDF**, **merge PDF**, and **PDF to Word**. Everything runs on your machine — files are never uploaded anywhere.

---

## 中文

### 功能

- **压缩 PDF**：四个档位 —— 轻度（只做无损清理，画质完全不变）、推荐、高压缩、极限；支持一次选择多个文件批量压缩；压缩后体积没有变小的文件会保留原文件并给出提示。
- **合并 PDF**：拖入或选择多个文件，可上下调整顺序，每个文件可选填页码范围（如 `1-3,5`），按列表顺序合并为一个 PDF。
- **PDF 转 Word**：把 PDF 转成可编辑的 `.docx`，可选只转换指定页码。

### 使用

1. 下载或自行打包 `PDF工具箱.exe`（单文件，约 81 MB）。
2. 双击运行。需要 Windows 10/11 自带的 Microsoft Edge WebView2 运行时（系统一般已预装）。
3. 把 PDF 拖进窗口，或点击虚线框选择文件，然后点击对应按钮。

输出文件默认保存在源文件旁边：

- 压缩：`原文件名_compressed.pdf`
- 合并：`第一个文件名_merged.pdf`
- 转 Word：`原文件名.docx`

每个功能都可以在界面里点击“更改”选择输出文件夹。同名文件已存在时会自动加 `(2)`、`(3)` 等后缀。

### 开发与测试

项目结构：

| 路径 | 说明 |
|---|---|
| `app/core/common.py` | 公共工具：错误类型、原子保存、页码范围解析 |
| `app/core/compress.py` | PDF 压缩 |
| `app/core/merge.py` | PDF 合并 |
| `app/core/toword.py` | PDF 转 Word |
| `app/main.py` | pywebview 窗口与前端 API |
| `web/` | 本地界面（HTML / CSS / JS，无外部资源） |
| `tests/` | 单元测试 |
| `pdf_toolbox.spec` | PyInstaller 打包配置 |
| `build_windows.bat` | Windows 一键打包脚本 |

核心逻辑是纯 Python 库，可脱离界面单独测试（需要 PyMuPDF 和 pdf2docx）：

```bash
python -m unittest tests.test_core tests.test_ui_api
```

### 重新打包 Windows exe

在 Windows 上运行 `build_windows.bat`：脚本会创建 `.venv-win` 虚拟环境、安装依赖并用 PyInstaller 按 `pdf_toolbox.spec` 打包，产物为 `dist\PDF工具箱.exe`。

为缩小体积，spec 中排除了三个功能用不到的大块依赖：OpenCV 的 ffmpeg 解码 DLL、PyMuPDF 的版面分析 ONNX 模型，以及 tkinter、PIL 等。

### 技术栈

- **界面**：[pywebview](https://pywebview.flowrl.com/)（复用系统 Edge WebView2，界面为本地 HTML/CSS/JS）
- **压缩与合并**：[PyMuPDF](https://pymupdf.readthedocs.io/)
- **PDF 转 Word**：[pdf2docx](https://github.com/ArtifexSoftware/pdf2docx)
- **打包**：[PyInstaller](https://pyinstaller.org/)

---

## English

### Features

- **Compress PDF**: four levels — Light (lossless cleanup only, identical quality), Recommended, Strong, and Extreme; batch-process multiple files at once; files that would not get smaller are left untouched and reported.
- **Merge PDF**: drop or pick multiple files, reorder them with up/down buttons, optionally give each file a page range (e.g. `1-3,5`), and merge them into one PDF in list order.
- **PDF to Word**: convert a PDF into an editable `.docx`, optionally limited to a page range.

### Usage

1. Download or build `PDF工具箱.exe` (single file, about 81 MB).
2. Double-click to run. Requires the Microsoft Edge WebView2 runtime (bundled with Windows 10/11 in most setups).
3. Drag PDFs into the window or click the dashed area to pick files, then press the action button.

Outputs are saved next to the source file by default:

- Compress: `name_compressed.pdf`
- Merge: `first-name_merged.pdf`
- PDF to Word: `name.docx`

Each tool has a "Change" link to pick a different output folder. Existing files are never overwritten — a `(2)`, `(3)`, … suffix is added instead.

### Development and testing

Project layout:

| Path | Purpose |
|---|---|
| `app/core/common.py` | Shared helpers: error type, atomic save, page-range parsing |
| `app/core/compress.py` | PDF compression |
| `app/core/merge.py` | PDF merging |
| `app/core/toword.py` | PDF to Word conversion |
| `app/main.py` | pywebview window and front-end API |
| `web/` | Local UI (HTML / CSS / JS, no external resources) |
| `tests/` | Unit tests |
| `pdf_toolbox.spec` | PyInstaller build configuration |
| `build_windows.bat` | One-step Windows build script |

The core is a plain Python library and can be tested without the UI (requires PyMuPDF and pdf2docx):

```bash
python -m unittest tests.test_core tests.test_ui_api
```

### Building the Windows exe

Run `build_windows.bat` on Windows. It creates a `.venv-win` virtual environment, installs dependencies, and runs PyInstaller with `pdf_toolbox.spec`. The result is `dist\PDF工具箱.exe`.

To keep the binary small, the spec excludes large dependencies none of the three tools need: OpenCV's ffmpeg decoding DLL, PyMuPDF's layout-analysis ONNX models, plus tkinter, PIL, and others.

### Tech stack

- **UI**: [pywebview](https://pywebview.flowrl.com/) (uses the system Edge WebView2; UI is local HTML/CSS/JS)
- **Compress and merge**: [PyMuPDF](https://pymupdf.readthedocs.io/)
- **PDF to Word**: [pdf2docx](https://github.com/ArtifexSoftware/pdf2docx)
- **Packaging**: [PyInstaller](https://pyinstaller.org/)
