@echo off
title SteticPro - Punto Laser Center (Manizales)
cd /d "%~dp0"

echo ============================================================
echo   Iniciando SteticPro - Punto Laser Center (Manizales)
echo ============================================================
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] No se encontro Python instalado en este PC.
    echo Por favor descarga Python desde https://www.python.org/downloads/
    echo IMPORTANTE: Marca la casilla "Add python.exe to PATH" al instalar.
    echo.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/2] Configurando entorno por primera vez (solo toma unos segundos)...
    python -m venv .venv
    if %errorlevel% neq 0 (
        echo [ERROR] No se pudo crear el entorno virtual.
        pause
        exit /b 1
    )
    echo [2/2] Instalando dependencias necesarias (Streamlit y Pandas)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>nul
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo [ERROR] No se pudieron instalar las dependencias. Verifica tu conexion a Internet.
        pause
        exit /b 1
    )
)

echo Abriendo SteticPro en tu navegador...
echo (No cierres esta ventana mientras uses la aplicacion)
echo.
".venv\Scripts\python.exe" -m streamlit run streamlit_app.py
pause
