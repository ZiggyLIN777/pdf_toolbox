@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv-win\Scripts\python.exe" (
    python -m venv .venv-win || goto :error
)

.venv-win\Scripts\python.exe -m pip install --disable-pip-version-check -q --upgrade pip || goto :error
.venv-win\Scripts\python.exe -m pip install --disable-pip-version-check -q -r requirements.txt -r requirements-build.txt || goto :error
.venv-win\Scripts\python.exe -m PyInstaller --noconfirm --clean pdf_toolbox.spec || goto :error

echo.
echo 打包完成: dist\PDF工具箱.exe
exit /b 0

:error
echo 打包失败,请看上面的错误信息。
exit /b 1
