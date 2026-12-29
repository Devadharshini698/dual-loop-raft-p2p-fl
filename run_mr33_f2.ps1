param(
    [ValidateSet('review','verify','execute','resume','status','watch','pause','summary')]
    [string]$Action = 'review',
    [string]$Review,
    [string]$Revision
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$py = (Resolve-Path '..\..\.venv\Scripts\python.exe').Path
$actual = (Get-FileHash -LiteralPath 'work\x33\batch\development\qualified-c12-review.json' -Algorithm SHA256).Hash.ToLowerInvariant()
$version = (Get-FileHash -LiteralPath 'results\revision11\11_8b\mr33_f2\release.json' -Algorithm SHA256).Hash.ToLowerInvariant()
if (($Review -and $Review -cne $actual) -or ($Revision -and $Revision -cne $version)) {
    throw 'Supplied review or release does not match disk.'
}
if ($Action -in @('execute','resume','verify')) {
    if ($Review -cne $actual -or $Revision -cne $version) { throw 'Supply both approved SHA-256 values.' }
    $prior = $env:X33_SESSION
    & "$PSScriptRoot\run_remaining.ps1" verify
    if ($LASTEXITCODE -ne 0 -or !$env:X33_SESSION -or $prior -eq $env:X33_SESSION) {
        throw 'Fresh regression and environment gate required.'
    }
}
if ($Action -eq 'watch') {
    while ($true) {
        & $py -B -u -m mr33_f2.batch status $actual $version
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Start-Sleep -Seconds 20
    }
}
& $py -B -u -m mr33_f2.batch $Action $actual $version
exit $LASTEXITCODE

