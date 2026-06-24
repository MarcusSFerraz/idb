@echo off
setlocal enableextensions

REM ============================================================
REM  idb.bat - inicia o idb.sh no Git Bash (eleva para admin)
REM  Portatil: funciona em qualquer pasta / qualquer computador
REM ============================================================

REM --- Eleva para administrador, se necessario ---
net session >nul 2>&1
if %errorLevel% neq 0 (
    powershell -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

REM --- O idb.sh esta na MESMA pasta deste .bat (%~dp0) ---
set "SCRIPT_WIN=%~dp0idb.sh"
if not exist "%SCRIPT_WIN%" (
    echo.
    echo ERRO: idb.sh nao encontrado em "%~dp0"
    echo Mantenha o idb.bat na mesma pasta do idb.sh.
    echo.
    pause
    exit /b 1
)
REM converte C:\pasta\idb.sh  ->  C:/pasta/idb.sh  (formato do bash)
set "SCRIPT_BASH=%SCRIPT_WIN:\=/%"

REM --- Localiza o git-bash.exe nos locais de instalacao comuns ---
set "GITBASH="
for %%P in (
    "%ProgramFiles%\Git\git-bash.exe"
    "%ProgramFiles(x86)%\Git\git-bash.exe"
    "%LocalAppData%\Programs\Git\git-bash.exe"
) do if not defined GITBASH if exist "%%~P" set "GITBASH=%%~P"

REM fallback: deriva a partir do 'git' que estiver no PATH
if not defined GITBASH for /f "delims=" %%G in ('where git 2^>nul') do call :derive_gitbash "%%G"

if not defined GITBASH (
    echo.
    echo ERRO: git-bash.exe nao encontrado.
    echo Instale o Git for Windows: https://git-scm.com/download/win
    echo.
    pause
    exit /b 1
)

REM --- Abre o Git Bash executando o idb.sh ---
start "" "%GITBASH%" -c "bash '%SCRIPT_BASH%'"
exit /b

REM ------------------------------------------------------------
REM  Sub-rotina: dado o caminho do git.exe (...\Git\cmd\git.exe),
REM  sobe um nivel ate a raiz do Git e procura o git-bash.exe.
REM ------------------------------------------------------------
:derive_gitbash
if defined GITBASH goto :eof
for %%I in ("%~dp1..") do set "GITROOT=%%~fI"
if exist "%GITROOT%\git-bash.exe" set "GITBASH=%GITROOT%\git-bash.exe"
goto :eof
