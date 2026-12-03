$tempDir = $env:TEMP
Write-Host "正在扫描临时目录: $tempDir"
$items = Get-ChildItem -Path $tempDir -Force -ErrorAction SilentlyContinue
$removed = 0
$skipped = 0
foreach ($item in $items) {
    try {
        Remove-Item -Path $item.FullName -Recurse -Force -ErrorAction Stop
        $removed++
    } catch {
        $skipped++
    }
}
Write-Host "清理完成：成功移除 $removed 项，跳过正在占用 $skipped 项。"
