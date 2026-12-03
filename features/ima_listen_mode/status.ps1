$proc = Get-Process -Name "ima.copilot" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($proc) {
    Write-Output "on"
    exit 0
} else {
    Write-Output "off"
    exit 1
}
