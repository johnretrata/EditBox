@echo off
chcp 65001 >nul
title EditBox
cd /d "%~dp0"

:: .venv (usado pelo GERAR_VERSOES.bat) aponta para o Python com que foi criado (linha "home" do pyvenv.cfg).
:: Se esse Python foi apagado (ex.: a pasta antiga KitEditor), o .venv nao funciona mais: apaga e usa o portatil.
set "VENV_HOME="
if exist ".venv\pyvenv.cfg" for /f "usebackq tokens=1,* delims== " %%A in (".venv\pyvenv.cfg") do if /i "%%A"=="home" set "VENV_HOME=%%B"
if defined VENV_HOME if not exist "%VENV_HOME%\python.exe" set "VENV_HOME="
if exist ".venv" if not defined VENV_HOME (
    echo O ambiente .venv antigo nao funciona mais. Removendo e usando o Python portatil...
    rmdir /s /q ".venv"
)

:: Ja preparado? Abre direto.
if defined VENV_HOME if exist ".venv\Lib\site-packages\PySide6" (
    start "" ".venv\Scripts\pythonw.exe" main.py
    exit /b
)
if exist "python\Lib\site-packages\PySide6" goto :abrir

:: Primeira vez: Python portatil (versao "embeddable" oficial do python.org) dentro da pasta python\
:: Nao usa instalador, nao mexe no registro nem no PATH: para remover, basta apagar a pasta.
set "PY_VER=3.12.10"
echo Primeira execucao: preparando o EditBox (uns 3 minutos)...
if not exist "python\python.exe" (
    if exist "python" rmdir /s /q "python"
    echo  - Baixando o Python %PY_VER% portatil do python.org...
    powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $z=Join-Path $env:TEMP 'py_embed.zip'; Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/%PY_VER%/python-%PY_VER%-embed-amd64.zip' -OutFile $z; Expand-Archive -Path $z -DestinationPath 'python' -Force; Remove-Item $z; $f=Get-ChildItem 'python\python*._pth' | Select-Object -First 1; (Get-Content $f.FullName) -replace '^#\s*import site','import site' | Set-Content $f.FullName; Add-Content $f.FullName '..'"
)
if not exist "python\python.exe" goto :erro

if not exist "python\Scripts\pip.exe" (
    echo  - Instalando o pip...
    powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://bootstrap.pypa.io/get-pip.py' -OutFile 'python\get-pip.py'"
    "python\python.exe" "python\get-pip.py" --no-warn-script-location -q || goto :erro
    del "python\get-pip.py" >nul 2>nul
)

echo  - Instalando a interface (PySide6, ~150 MB)...
"python\python.exe" -m pip install -q --no-warn-script-location -r requirements.txt || goto :erro

:abrir
start "" "python\pythonw.exe" main.py
exit /b

:erro
echo.
echo [ERRO] Nao foi possivel preparar o app. Verifique a internet ou o antivirus e tente de novo.
echo        Se o erro continuar, mande um print desta janela.
pause
