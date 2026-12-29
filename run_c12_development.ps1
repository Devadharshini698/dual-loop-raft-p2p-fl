param(
    [ValidateSet('status','verify','development')]
    [string]$Action = 'status',
    [Parameter(Mandatory=$true)]
    [ValidatePattern('^[a-f0-9]{64}$')]
    [string]$Review
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$py = (Resolve-Path '..\..\.venv\Scripts\python.exe').Path
$pin = 'results\revision11\11_8b\mr33c12\revision.json'
if ((Get-FileHash -LiteralPath $pin -Algorithm SHA256).Hash -ne $Review) {
    throw 'Unexpected review checksum.'
}
if ($Action -ne 'status') {
    $prior = $env:X33_SESSION
    & "$PSScriptRoot\run_remaining.ps1" verify
    if ($LASTEXITCODE -ne 0 -or !$env:X33_SESSION -or $env:X33_SESSION -eq $prior) {
        throw 'Fresh frozen regression and environment gate required.'
    }
}
& $py -B -u -m c12_review.continue_dev $Action $Review
exit $LASTEXITCODE

