param(
    [ValidateSet('review','verify','execute','resume','status','watch','pause','summary')]
    [string]$Action = 'review',
    [string]$Review,
    [string]$Revision
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$py = (Resolve-Path '..\..\.venv\Scripts\python.exe').Path
$qualification = 'work\x33\batch\development\qualified-c12-review.json'
$pin = 'results\revision11\11_8b\mr33_formal\release.json'
$actual = (Get-FileHash -LiteralPath $qualification -Algorithm SHA256).Hash.ToLowerInvariant()
$version = (Get-FileHash -LiteralPath $pin -Algorithm SHA256).Hash.ToLowerInvariant()
if ($Action -in @('execute','resume','verify')) {
    if ($Review -cne $actual -or $Revision -cne $version) { throw 'Supply the reviewed qualification and release hashes.' }
    $prior = $env:X33_SESSION
    & "$PSScriptRoot\run_remaining.ps1" verify
    if ($LASTEXITCODE -ne 0 -or !$env:X33_SESSION -or $prior -eq $env:X33_SESSION) {
        throw 'Fresh full regression and environment preflight required.'
    }
}
if ($Action -eq 'watch') {
    while ($true) {
        & $py -B -u -m mr33_formal.batch status $actual $version
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Start-Sleep -Seconds 20
    }
}
& $py -B -u -m mr33_formal.batch $Action $actual $version
exit $LASTEXITCODE

