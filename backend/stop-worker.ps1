$ErrorActionPreference = 'Stop'
$backendPath = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$escapedRoot = [regex]::Escape($backendPath)
$workspaceArgument = '(?:^|\s)--workspace\s+(?:"{0}"|{0})(?:\s|$)' -f $escapedRoot
Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '^(python|pythonw)\.exe$' -and
    $_.CommandLine -match '(?:^|\s)-m\s+app\.creation_worker(?:\s|$)' -and
    $_.CommandLine -match $workspaceArgument
} | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
