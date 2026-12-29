@echo off
chcp 65001 >nul
set "SCRIPT=%~dp0host\install.py"
if not exist "%SCRIPT%" goto unzip
py -3 --version >nul 2>&1 && set "PY=py -3" && goto run
python --version >nul 2>&1 && set "PY=python" && goto run
echo Python이 없어요. https://www.python.org/downloads/ 에서 설치한 뒤 다시 실행하세요.
goto end

:unzip
echo 압축을 먼저 풀고, 풀린 폴더 안의 install.bat을 실행하세요.
goto end

:run
%PY% -X utf8 "%SCRIPT%"

:end
echo.
pause
