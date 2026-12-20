@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
where pythonw >nul 2>&1
if %ERRORLEVEL%==0 (
    start "" pythonw "%SCRIPT_DIR%NodeLang-SRC.pyw"
    exit /b 0
)
python "%SCRIPT_DIR%NodeLang-SRC.pyw"
exit /b %ERRORLEVEL%
