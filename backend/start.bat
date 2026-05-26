@echo off
echo ========================================
echo   建筑施工进度4D模拟平台 - 后端服务
echo ========================================
echo.

cd /d "%~dp0"

echo [1/3] 检查Python环境...
python --version
if %errorlevel% neq 0 (
    echo 错误: 未找到Python，请先安装Python 3.8+
    pause
    exit /b 1
)

echo.
echo [2/3] 安装依赖...
python -m pip install -r requirements.txt

echo.
echo [3/3] 启动后端服务...
echo 服务地址: http://localhost:5000
echo 按 Ctrl+C 停止服务
echo.

python app.py
