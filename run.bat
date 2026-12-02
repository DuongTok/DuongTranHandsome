@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [Photobooth] Chua tim thay moi truong ao .venv. Dang tao moi truong ao...
    python -m venv .venv
    if errorlevel 1 (
        echo [Loi] Khong the tao .venv. Hay cai Python 3.11 hoac 3.12 truoc.
        pause
        exit /b 1
    )
    echo [Photobooth] Dang cai dat thu vien tu requirements.txt...
    ".venv\Scripts\pip.exe" install -r requirements.txt
)

echo [Photobooth] Dang khoi chay Digital Photobooth...
".venv\Scripts\python.exe" main.py
if errorlevel 1 (
    echo [Loi] Ung dung ket thuc voi ma loi %errorlevel%.
    pause
)
