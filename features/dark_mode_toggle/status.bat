@echo off
for /f "tokens=3" %%a in ('reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize" /v AppsUseLightTheme 2^>nul ^| find "AppsUseLightTheme"') do (
    if "%%a"=="0x0" (
        echo on
        exit /b 0
    ) else (
        echo off
        exit /b 1
    )
)
echo off
exit /b 1
