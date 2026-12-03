$exe = $env:NOTION_EXE
if ([string]::IsNullOrWhiteSpace($exe)) {
    $exe = Join-Path $env:LOCALAPPDATA "Programs\Notion\Notion.exe"
}

if (-not (Test-Path $exe)) {
    Write-Error "找不到 Notion 程序: $exe"
    exit 1
}

$existing = Get-Process -Name "Notion" -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "检测到 Notion 已在运行，正在重启以启用监听模式 (--force-renderer-accessibility)..."
    Stop-Process -Name "Notion" -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 1500
}

Write-Host "正在以监听模式启动 Notion..."
Start-Process -FilePath $exe -ArgumentList "--force-renderer-accessibility"
Start-Sleep -Seconds 2
Write-Host "Notion 监听模式已启动"
