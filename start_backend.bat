@echo off
echo ============================================
echo   智能废弃物分类与回收助手 - 后端启动
echo ============================================
echo.

cd /d "%~dp0backend"

echo [1/4] 检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到Python，请确保已安装Python 3.8+
    pause
    exit /b 1
)
echo [OK] Python已安装

echo.
echo [2/4] 检查虚拟环境...
if not exist "venv" (
    echo [信息] 未找到虚拟环境，正在创建...
    python -m venv venv
    echo [OK] 虚拟环境创建成功
) else (
    echo [OK] 虚拟环境已存在
)

echo.
echo [3/4] 激活虚拟环境并安装依赖...
call venv\Scripts\activate.bat

if not exist "venv\Lib\site-packages\flask" (
    echo [信息] 正在安装依赖包...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [错误] 依赖安装失败
        pause
        exit /b 1
    )
    echo [OK] 依赖安装成功
) else (
    echo [OK] 依赖已安装
)

echo.
echo [4/4] 启动Flask服务器...
echo.
echo ============================================
echo   服务已启动!
echo   后端API地址: http://localhost:5000
echo   请在浏览器中打开前端页面进行测试
echo ============================================
echo.
echo 按 Ctrl+C 停止服务器
echo.

python app.py

pause
