$ErrorActionPreference = 'Stop'
$backendPath = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$pythonPath = Join-Path $backendPath '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $pythonPath)) {
    $pythonPath = 'D:\kft\miniconda\envs\ai-media\python.exe'
}
if (!(Test-Path -LiteralPath $pythonPath)) {
    $pythonPath = (Get-Command python.exe -ErrorAction Stop).Source
}
$escapedRoot = [regex]::Escape($backendPath)
$workspaceArgument = '(?:^|\s)--workspace\s+(?:"{0}"|{0})(?:\s|$)' -f $escapedRoot
$running = Get-CimInstance Win32_Process | Where-Object {
    $_.Name -match '^(python|pythonw)\.exe$' -and
    $_.CommandLine -match '(?:^|\s)-m\s+app\.creation_worker(?:\s|$)' -and
    $_.CommandLine -match $workspaceArgument
}
if ($running) { exit 0 }
$stdout = Join-Path $backendPath 'creation-worker.log'
$stderr = Join-Path $backendPath 'creation-worker-error.log'
Start-Process -FilePath $pythonPath -ArgumentList @('-m', 'app.creation_worker', '--workspace', ('"' + $backendPath + '"')) -WorkingDirectory $backendPath -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr
