@echo off
setlocal

set "IS_NODELANG=0"
if /I "%~x1"==".node" set "IS_NODELANG=1"
if /I "%~1"=="server" if /I "%~2"=="start" set "IS_NODELANG=1"
if /I "%~1"=="server" if /I "%~2"=="stop" set "IS_NODELANG=1"
if /I "%~1"=="server" if /I "%~2"=="restart" set "IS_NODELANG=1"
if /I "%~1"=="server" if /I "%~2"=="status" set "IS_NODELANG=1"
if /I "%~1"=="src" set "IS_NODELANG=1"
if /I "%~1"=="run" if /I "%~x2"==".node" set "IS_NODELANG=1"
if /I "%~1"=="tokens" if /I "%~x2"==".node" set "IS_NODELANG=1"
if /I "%~1"=="ast" if /I "%~x2"==".node" set "IS_NODELANG=1"

if "%IS_NODELANG%"=="1" (
    nodelang %*
    exit /b %ERRORLEVEL%
)

if exist "C:\Program Files\nodejs\node.exe" (
    "C:\Program Files\nodejs\node.exe" %*
    exit /b %ERRORLEVEL%
)

set "REAL_NODE="
for /f "delims=" %%I in ('where node.exe 2^>nul') do (
    if not defined REAL_NODE set "REAL_NODE=%%I"
)

if defined REAL_NODE (
    "%REAL_NODE%" %*
    exit /b %ERRORLEVEL%
)

echo Error: Node.js executable (node.exe) not found in PATH. 1>&2
exit /b 1
