@echo off
echo ========================================
echo   建筑施工进度4D模拟平台 - 前端服务
echo ========================================
echo.

cd /d "%~dp0"

echo 正在启动前端HTTP服务器...
echo 服务地址: http://localhost:8000
echo 按 Ctrl+C 停止服务
echo.

python -m http.server 8000
