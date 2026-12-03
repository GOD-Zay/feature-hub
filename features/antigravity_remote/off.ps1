$port = $env:CDP_PORT
if ([string]::IsNullOrWhiteSpace($port)) { $port = "9333" }

$conn = Get-NetTCPConnection -LocalPort ([int]$port) -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($conn) {
    Write-Host "正在停止监听端口 $port 的进程 (PID: $($conn.OwningProcess))..."
    Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1
    Write-Host "已关闭 Antigravity 远程模式"
} else {
    Write-Host "端口 $port 当前未监听，无需关闭"
}
