@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo  E听说 - 本地题目内容编辑器（源码运行）
echo  仅监听本地回环 127.0.0.1，不对外联网。
echo  关闭此窗口即停止服务。
echo ============================================
echo.

rem 依次尝试 python / py -3 / python3，兼容不同电脑的安装方式
set "PY="
where python >nul 2>nul
if %errorlevel%==0 set "PY=python"
if not defined PY (
  where py >nul 2>nul
  if %errorlevel%==0 set "PY=py -3"
)
if not defined PY (
  where python3 >nul 2>nul
  if %errorlevel%==0 set "PY=python3"
)
if not defined PY (
  echo [错误] 未找到 Python 3。
  echo 请先到 https://www.python.org/downloads/ 安装 Python 3，
  echo 安装时勾选 "Add Python to PATH"，然后重新双击本文件。
  pause
  exit /b
)
echo 使用解释器: %PY%

rem 自动安装依赖：若 requirements.txt 去掉注释后有实际内容，则安装（已装会跳过）
if exist requirements.txt (
  findstr /r /v /c:"^#" /c:"^$" /c:"^ " requirements.txt >nul 2>nul
  if not errorlevel 1 (
    echo 检测到依赖清单，正在检查并安装...
    %PY% -m pip install -r requirements.txt --quiet --disable-pip-version-check
    if errorlevel 1 echo [警告] 依赖安装失败，仍尝试启动。
  )
)

echo 正在启动...
echo.
%PY% "editor_server.py"
pause
