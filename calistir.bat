@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
echo.
echo === PostgreSQL Indeks Demosu kuruluyor / calistiriliyor ===
if not exist ".venv\Scripts\python.exe" (
    echo Sanal ortam olusturuluyor...
    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt
)
.venv\Scripts\python.exe demo.py %*
echo.
echo Bitti. Sonuclar "sonuclar" klasorunde, grafikler "grafikler" klasorunde.
pause
