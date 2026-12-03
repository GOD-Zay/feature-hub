$exe = $env:IMA_EXE
if ([string]::IsNullOrWhiteSpace($exe)) {
    $exe = "D:\Program Files\ima.copilot\ima.copilot.exe"
}

if (-not (Test-Path $exe)) {
    Write-Error "找不到 ima.copilot 程序: $exe"
    exit 1
}

Write-Host "正在以监听模式 (--force-renderer-accessibility) 启动 ima.copilot..."
Start-Process -FilePath $exe -ArgumentList "--force-renderer-accessibility"
Start-Sleep -Seconds 2
Write-Host "ima 监听模式已启动"
