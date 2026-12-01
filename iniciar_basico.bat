@echo off
chcp 65001 >nul
cd /d "%~dp0"

if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
) else (
    echo [AVISO] No se encontro el entorno virtual .venv. Se intentara usar Python del sistema.
)

python agente_basico.py
if errorlevel 1 (
    echo.
    echo [ERROR] El agente finalizo con un codigo de error.
    pause
)
