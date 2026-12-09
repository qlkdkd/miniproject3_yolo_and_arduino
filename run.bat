@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 물체 분류 프로그램 시작 (카메라 1 창이 뜹니다. 종료: 창에서 q 또는 창 닫기)
py python\classifier.py %*
echo.
echo 프로그램이 종료되었습니다.
pause
