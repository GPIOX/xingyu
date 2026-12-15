@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "PYTHONUTF8=1"
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PS%" (
    echo Windows PowerShell 5.1 is required. Please use Windows 10 or later.
    exit /b 1
)
"%PS%" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0scripts\start-windows.ps1" %*
set "code=%errorlevel%"
if not "%code%"=="0" if "%~1"=="" if not defined CI pause
exit /b %code%
