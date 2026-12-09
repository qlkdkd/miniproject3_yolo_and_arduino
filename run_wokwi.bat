@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Wokwi 시뮬레이터와 연결합니다 (VS Code 에서 Wokwi 시뮬레이션을 먼저 시작하세요)
echo   웹캠 대신 검증 사진을 쓰려면: run_wokwi.bat --images training_model\yolo_dataset\images\val
py python\classifier.py --port rfc2217://localhost:4000 %*
echo.
echo 프로그램이 종료되었습니다.
pause
