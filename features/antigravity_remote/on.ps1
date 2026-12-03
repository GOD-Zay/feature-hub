$exe = $env:ANTIGRAVITY_EXE
if ([string]::IsNullOrWhiteSpace($exe)) {
    $exe = Join-Path $env:LOCALAPPDATA "Programs\antigravity\Antigravity.exe"
}
$port = $env:CDP_PORT
if ([string]::IsNullOrWhiteSpace($port)) { $port = "9333" }

if (-not (Test-Path $exe)) {
    Write-Error "找不到 Antigravity 程序: $exe"
    exit 1
}

Write-Host "正在以远程调试模式 (CDP $port) 启动 Antigravity..."
Start-Process -FilePath $exe -ArgumentList "--remote-debugging-port=$port"
Start-Sleep -Seconds 2
Write-Host "已发送启动指令 (端口: $port)"
