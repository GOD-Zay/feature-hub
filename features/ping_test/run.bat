@echo off
chcp 65001 >nul
if "%TARGET_HOST%"=="" set TARGET_HOST=223.5.5.5
if "%PING_COUNT%"=="" set PING_COUNT=4
echo 正在测试与 %TARGET_HOST% 的连通性（共 %PING_COUNT% 次）...
ping -n %PING_COUNT% %TARGET_HOST%
