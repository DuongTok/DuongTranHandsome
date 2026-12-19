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

if not exist "tools\cloudflared.exe" (
    where cloudflared >nul 2>&1
    if errorlevel 1 (
        echo [Photobooth] Dang tai cloudflared.exe de mo QR Public 4G/5G...
        if not exist "tools" mkdir "tools"
        powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' -OutFile 'tools\cloudflared.exe' } catch { Write-Host '[Canh bao] Chua tai duoc cloudflared.exe (van chay duoc QR LAN).' }"
    )
)

echo [Photobooth] Dang khoi chay Digital Photobooth...
".venv\Scripts\python.exe" main.py
if errorlevel 1 (
    echo [Loi] Ung dung ket thuc voi ma loi %errorlevel%.
    pause
)
