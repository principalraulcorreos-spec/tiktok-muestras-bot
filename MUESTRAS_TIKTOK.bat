@echo off
chcp 65001 >nul
title TikTok Shop — Muestras Gratis
color 0A

echo.
echo  ============================================
echo   TikTok Shop - Automatizador de Muestras
echo  ============================================
echo.
echo  Conecta tu celular por USB y asegurate de
echo  que este en modo Depuracion USB activado.
echo.

python "%~dp0tiktok_muestras.py"

if errorlevel 1 (
    echo.
    echo  [ERROR] El script termino con error.
    pause
)
