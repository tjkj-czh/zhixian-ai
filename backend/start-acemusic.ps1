param(
    [Parameter(Mandatory = $true)][string]$CliPath,
    [Parameter(Mandatory = $true)][ValidateRange(1, 65535)][int]$Port,
    [Parameter(Mandatory = $true)][string]$Models
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $CliPath -PathType Leaf)) {
    Write-Error "ACE Music CLI not found at $CliPath"
    exit 2
}
if (-not (Test-Path -LiteralPath $Models -PathType Container)) {
    Write-Error "ACE Music model directory not found at $Models"
    exit 2
}

try {
    $setup = & $CliPath setup --json | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or -not $setup.python -or -not (Test-Path -LiteralPath $setup.python -PathType Leaf)) {
        throw "ACE Music Python runtime is not ready"
    }
} catch {
    Write-Error "Unable to prepare the ACE Music runtime. $($_.Exception.Message)"
    exit 2
}

$env:ACEMUSIC_PYTHON = $setup.python
$env:ACEMUSIC_HOST = "http://127.0.0.1:$Port"
$env:VLLM_CACHE_ROOT = "D:\CZH\.vllm"
New-Item -ItemType Directory -Path $env:VLLM_CACHE_ROOT -Force | Out-Null
& $CliPath service start --model flash --port $Port --lm-backend vllm --precision mxfp8 --models $Models
exit $LASTEXITCODE
