$procs = Get-Process -Name "ima.copilot" -ErrorAction SilentlyContinue
if ($procs) {
    Write-Host "正在关闭 ima.copilot..."
    Stop-Process -Name "ima.copilot" -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1
    Write-Host "ima.copilot 已关闭"
} else {
    Write-Host "ima.copilot 当前未运行"
}
