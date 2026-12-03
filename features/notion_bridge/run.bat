@echo off
chcp 65001 >nul
if "%BRIDGE_DIR%"=="" set "BRIDGE_DIR=%USERPROFILE%\.gemini\antigravity\scratch\notion-antigravity-bridge"
if not exist "%BRIDGE_DIR%\index.js" (
    echo 找不到 Notion 桥接程序入口文件: %BRIDGE_DIR%\index.js
    exit /b 1
)
cd /d "%BRIDGE_DIR%"
echo 正在启动 Notion 笔记实时监听 ^<-^> Antigravity 桥接服务...
:loop
node index.js
echo.
echo [监听程序已退出，2秒后自动重启...]
timeout /t 2 /nobreak >nul
goto loop
