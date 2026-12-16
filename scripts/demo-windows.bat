@echo off
rem Demo offline de AgentForge para Windows (sin API key y sin red).
rem Uso: doble clic, o desde CMD/PowerShell:  scripts\demo-windows.bat
rem Usa "python -m agentforge" porque la carpeta Scripts de Python suele no estar en el PATH.
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0.."

python --version >nul 2>&1
if errorlevel 1 (
  echo No se encontro Python. Instala Python 3.11 o superior y marca "Add python.exe to PATH".
  goto :fail
)

echo === 0/3 Instalando AgentForge y sus herramientas (la primera vez tarda) ===
python -m pip install -q -e ".[dev]"
if errorlevel 1 goto :fail

if exist runs\demo rmdir /s /q runs\demo

echo.
echo === 1/3 Corrida completa del pipeline (respuestas pregrabadas, no es la API real) ===
python -m agentforge demo --out runs\demo
if errorlevel 1 goto :fail

echo.
echo === 2/3 Verificacion independiente del proyecto generado ===
python -m agentforge check runs\demo\project
if errorlevel 1 goto :fail

echo.
echo === 3/3 Informe de la corrida ===
type runs\demo\REPORT.md

echo.
echo Listo. Resultados en runs\demo
pause
exit /b 0

:fail
echo.
echo La demo fallo. Copia el mensaje de arriba para diagnosticarlo.
pause
exit /b 1
