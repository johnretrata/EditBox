@echo off
chcp 65001 >nul
title Gerar instalador e versao portatil
cd /d "%~dp0"

set "PYV="
if exist "python\python.exe" set "PYV=python\python.exe"
set "VENV_HOME="
if exist ".venv\pyvenv.cfg" for /f "usebackq tokens=1,* delims== " %%A in (".venv\pyvenv.cfg") do if /i "%%A"=="home" set "VENV_HOME=%%B"
if defined VENV_HOME if exist "%VENV_HOME%\python.exe" if exist ".venv\Scripts\python.exe" set "PYV=.venv\Scripts\python.exe"
if not defined PYV (
    echo Rode o INICIAR.bat uma vez antes de gerar as versoes.
    pause
    exit /b
)

:: Nome e versao vem de editbox\__init__.py
for /f "usebackq delims=" %%N in (`%PYV% -c "from editbox import APP_NOME; print(APP_NOME)"`) do set "NOME=%%N"
for /f "usebackq delims=" %%V in (`%PYV% -c "from editbox import APP_VERSAO; print(APP_VERSAO)"`) do set "VERSAO=%%V"
if not exist "versoes" mkdir "versoes"

echo ======================================================
echo   %NOME% %VERSAO%: gerando programa, instalador e portatil
echo ======================================================

:: 1. Programa (.exe + pasta _internal) com o PyInstaller
echo.
echo [1/3] Gerando o programa (leva alguns minutos)...
"%PYV%" -m pip install --quiet pyinstaller
if exist "build" rmdir /s /q "build"
"%PYV%" -m PyInstaller --noconfirm --clean --onedir --windowed --name "%NOME%" --icon "%~dp0assets\editbox.ico" --distpath "%~dp0build\dist" --workpath "%~dp0build\work" --specpath "%~dp0build" --add-data "%~dp0editbox\core\whisper_motor.py;editbox\core" main.py
if not exist "build\dist\%NOME%\%NOME%.exe" goto :erro_exe
if not exist "build\dist\%NOME%\_internal\editbox\core\whisper_motor.py" goto :erro_exe

:: 2. Instalador (Inno Setup). Se nao tiver, baixa e instala so para este usuario.
echo.
echo [2/3] Gerando o instalador...
call :achar_iscc
if not defined ISCC (
    echo Inno Setup nao encontrado. Baixando do site oficial jrsoftware.org...
    powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://github.com/jrsoftware/issrc/releases/download/is-6_7_4/innosetup-6.7.4.exe' -OutFile (Join-Path $env:TEMP 'innosetup.exe')"
    "%TEMP%\innosetup.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /CURRENTUSER
    call :achar_iscc
)
if not defined ISCC (
    echo [AVISO] Nao foi possivel instalar o Inno Setup. O instalador nao foi gerado, mas a versao portatil sera.
) else (
    "%ISCC%" /Q /DAppName="%NOME%" /DAppVersion="%VERSAO%" "instalador\editbox.iss"
)

:: 3. Versao portatil: a mesma pasta + portatil.txt, compactada em .zip
echo.
echo [3/3] Gerando a versao portatil...
> "build\dist\%NOME%\portatil.txt" echo Com este arquivo aqui, o %NOME% guarda tudo nesta pasta (modo portatil).
copy /y "LEIA-ME.md" "build\dist\%NOME%\" >nul
set "ZIP=%~dp0versoes\%NOME%-%VERSAO%-Portatil.zip"
if exist "%ZIP%" del "%ZIP%"
powershell -NoProfile -Command "Compress-Archive -Path '%~dp0build\dist\%NOME%' -DestinationPath $env:ZIP"

echo.
echo ======================================================
echo Pronto! Arquivos na pasta "versoes":
dir /b "versoes\%NOME%-%VERSAO%-*"
echo ======================================================
start "" explorer "%~dp0versoes"
pause
exit /b

:achar_iscc
set "ISCC="
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
goto :eof

:erro_exe
echo.
echo [ERRO] O programa nao foi gerado. Veja as mensagens acima.
pause
