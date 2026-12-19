@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo  打包【E听说-本地题目内容编辑器】为单文件 exe
echo  源码完整保留；exe 输出到源码目录之外
echo ============================================
echo.

rem 探测 Python：python / py -3 / python3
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
  echo [错误] 未找到 Python 3，请先安装 Python 3 并加入 PATH
  pause
  exit /b
)
echo 使用解释器: %PY%

rem 自动安装打包依赖 PyInstaller（缺失才装）
%PY% -c "import PyInstaller" >nul 2>nul
if errorlevel 1 (
  echo [准备] 未检测到 PyInstaller，正在自动安装...
  %PY% -m pip install pyinstaller --quiet --disable-pip-version-check
  if errorlevel 1 (
    echo [错误] PyInstaller 安装失败，请检查网络后重试。
    pause
    exit /b
  )
  echo [准备] PyInstaller 安装完成。
)

echo [1/4] 清理旧的构建缓存...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist "题目内容编辑器.spec" del /q "题目内容编辑器.spec"
if exist editor_server.spec del /q editor_server.spec

echo [2/4] 正在打包单文件 exe（可能需要 2-3 分钟）...
%PY% -m PyInstaller --noconfirm --onefile --console --name "题目内容编辑器" ^
  --add-data "web;web" ^
  editor_server.py
if errorlevel 1 (
  echo [错误] 打包失败
  pause
  exit /b
)

echo [3/4] 输出到源码目录之外...
set "OUTDIR=%~dp0..\E听说题目编辑器"
if not exist "%OUTDIR%" mkdir "%OUTDIR%"
copy /y "dist\题目内容编辑器.exe" "%OUTDIR%\题目内容编辑器.exe" >nul
copy /y "LICENSE" "%OUTDIR%\LICENSE" >nul
if exist "README.md" copy /y "README.md" "%OUTDIR%\README.md" >nul

echo [4/4] 清理构建缓存...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist "题目内容编辑器.spec" del /q "题目内容编辑器.spec"

echo.
echo ============================================
echo  打包完成！
echo  单文件 exe：%OUTDIR%\题目内容编辑器.exe
echo  源码位置：本目录（editor_server.py / web / 启动.bat）
echo ============================================
pause
