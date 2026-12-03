@echo off
chcp 65001 >nul
if "%BOT_DIR%"=="" set "BOT_DIR=%USERPROFILE%\.gemini\antigravity\scratch\antigravity-telegram-suite"
if not exist "%BOT_DIR%\src\watchdog.js" (
    echo 找不到机器人入口文件: %BOT_DIR%\src\watchdog.js
    exit /b 1
)
cd /d "%BOT_DIR%"
echo 正在启动 Antigravity Telegram 机器人...
node src/watchdog.js
