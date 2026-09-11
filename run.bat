@echo off
title Motion Manga AI Server
echo ========================================================
echo         Starting Motion Manga AI Server
echo ========================================================

cd /d "%~dp0"

echo [1/2] Freeing port 8000 if occupied...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"

echo [2/2] Starting backend on http://127.0.0.1:8000 ...
.\venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
