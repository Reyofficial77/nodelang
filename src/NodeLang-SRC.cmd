@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
if exist "%SCRIPT_DIR%nodelang-src.exe" (
    start "" "%SCRIPT_DIR%nodelang-src.exe" %*
    exit /b 0
)
if exist "%SCRIPT_DIR%NodeLang-SRC.exe" (
    start "" "%SCRIPT_DIR%NodeLang-SRC.exe" %*
    exit /b 0
)
if exist "%SCRIPT_DIR%rust\target\release\nodelang-src.exe" (
    start "" "%SCRIPT_DIR%rust\target\release\nodelang-src.exe" %*
    exit /b 0
)
where pythonw >nul 2>&1
if %ERRORLEVEL%==0 (
    start "" pythonw "%SCRIPT_DIR%NodeLang-SRC.pyw"
    exit /b 0
)
python "%SCRIPT_DIR%NodeLang-SRC.pyw"
exit /b %ERRORLEVEL%
