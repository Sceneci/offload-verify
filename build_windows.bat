@echo off
REM Builds "dist\Offload Verify.exe" with the abharfilms icon (run on Windows with Python installed)
cd /d "%~dp0"
py -m pip install -r requirements.txt
py -m PyInstaller --noconfirm OffloadVerify.spec
echo Done: dist\Offload Verify.exe
pause
