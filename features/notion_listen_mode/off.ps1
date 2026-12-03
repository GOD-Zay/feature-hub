$procs = Get-Process -Name "Notion" -ErrorAction SilentlyContinue
if ($procs) {
    Write-Host "正在关闭 Notion..."
    Stop-Process -Name "Notion" -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1
    Write-Host "Notion 已关闭"
} else {
    Write-Host "Notion 当前未运行"
}
