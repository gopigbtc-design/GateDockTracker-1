@echo off
REM ===========================================================================
REM  Gate & Dock Tracker - Windows release build
REM  Needs on the BUILD PC only (not on the customer PC):
REM    Python 3.12 x64, Node.js 20+, Inno Setup 6 (iscc on PATH or default folder)
REM  Licensing values are already in backend\app\licensing\license_config.py (LIC_* variables only override them)
REM  Output: dist\GateDockTracker-Setup-<version>.exe  (single self-contained installer)
REM ===========================================================================
setlocal
set VERSION=1.0.0
cd /d "%~dp0\.."

echo [1/5] Building web application...
pushd frontend
call npm ci || goto :error
call npm run build || goto :error
popd

echo [2/5] Creating Python environment...
if not exist .buildvenv py -3.12 -m venv .buildvenv || python -m venv .buildvenv || goto :error
call .buildvenv\Scripts\activate.bat
python -m pip install --upgrade pip >nul
pip install -r backend\requirements.txt pyinstaller==6.22.3 || goto :error

echo [3/5] Writing license constants...
python packaging\inject_license.py || goto :error

echo [4/5] Bundling server with PyInstaller...
pyinstaller packaging\gdt.spec --noconfirm --clean --distpath dist --workpath build || goto :error

echo [5/5] Creating installer...
set ISCC=iscc
where iscc >nul 2>nul || set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
%ISCC% /DAppVersion=%VERSION% packaging\installer.iss || goto :error

echo.
echo Done: dist\GateDockTracker-Setup-%VERSION%.exe
exit /b 0
:error
echo Build failed.
exit /b 1
