$port = $env:CDP_PORT
if ([string]::IsNullOrWhiteSpace($port)) { $port = "9333" }

$conn = Get-NetTCPConnection -LocalPort ([int]$port) -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($conn) {
    Write-Output "on"
    exit 0
} else {
    Write-Output "off"
    exit 1
}
