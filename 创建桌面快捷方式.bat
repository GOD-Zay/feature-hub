@echo off
chcp 65001 >nul
set "BASE_DIR=%~dp0"
if "%BASE_DIR:~-1%"=="\" set "BASE_DIR=%BASE_DIR:~0,-1%"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$sc = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\FeatureHub 功能库.lnk'); " ^
  "$sc.TargetPath = 'wscript.exe'; " ^
  "$sc.Arguments = '\"%BASE_DIR%\启动功能库.vbs\"'; " ^
  "$sc.WorkingDirectory = '%BASE_DIR%'; " ^
  "$sc.IconLocation = 'shell32.dll,21'; " ^
  "$sc.Description = 'FeatureHub 个人自动化功能库'; " ^
  "$sc.Save()"
echo 已在桌面创建快捷方式「FeatureHub 功能库」！
pause
