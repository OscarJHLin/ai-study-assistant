@echo off
echo ======================================
echo AI Study Assistant 构建脚本
echo ======================================
echo.

:: 创建虚拟环境
python -m venv venv
call venv\Scripts\activate

:: 安装依赖
echo 安装依赖...
pip install -r requirements.txt

:: 打包
echo.
echo 开始打包...
pyinstaller --onefile --noconsole --name "AIStudyAssistant" --add-data ".;." main.py

echo.
echo ======================================
echo 构建完成！
echo 输出目录: dist\AIStudyAssistant.exe
echo ======================================
pause
