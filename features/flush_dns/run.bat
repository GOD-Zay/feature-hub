@echo off
chcp 65001 >nul
echo 正在刷新 DNS 解析缓存...
ipconfig /flushdns
