param([ValidateSet('verify','development')][string]$Action='verify')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$root=(Resolve-Path '..\..').Path
$py="$root\.venv\Scripts\python.exe"
$env:TEMP=(Resolve-Path "$root\flower_native_temp").Path
$env:TMP=$env:TEMP
$env:TMPDIR=$env:TEMP
$session=[guid]::NewGuid().ToString('N')
$index="$PSScriptRoot\results\revision11\11_8b\instrumentation_v21"
$log="$index\$session.txt"
function Invoke-RevisionCheck([string[]]$Arguments) {
    & $py @Arguments | Tee-Object -FilePath $log -Append
    $code=$LASTEXITCODE
    "$Arguments exit $code" | Tee-Object -FilePath $log -Append
    if ($code -ne 0) { throw "Stopped with exit $code. See $log" }
}
try {
    Invoke-RevisionCheck @('-m','evidence_v21.revision')
    if ($Action -eq 'development' -and (Test-Path 'work\ev21\results\revision11\11_8b\formal_evaluation\qualified.json')) {
        throw 'A qualification already exists. Preserve it and review before any new attempt.'
    }
    Invoke-RevisionCheck @('-m','pytest','-q','-p','no:cacheprovider',"--basetemp=$env:TEMP\v21std_$session",'--tb=short')
    Invoke-RevisionCheck @('-m','pytest','-q','-p','no:cacheprovider',"--basetemp=$env:TEMP\v21strict_$session",'--tb=short','-c','pytest_118b.ini')
    $reports=Select-String -Path $log -Pattern '^(\d+) passed in '
    if ($reports.Count -ne 2 -or $reports[0].Matches[0].Groups[1].Value -ne $reports[1].Matches[0].Groups[1].Value -or [int]$reports[0].Matches[0].Groups[1].Value -lt 430) {
        throw 'Both complete clean pytest summaries required before development.'
    }
    Push-Location 'work\ev21'
    try {
        Invoke-RevisionCheck @('run_revision11_8b_batch.py','--preflight')
        if ($Action -eq 'development') {
            Invoke-RevisionCheck @('run_revision11_8b_batch.py','--development')
        }
    } finally { Pop-Location }
    if ($Action -eq 'development') {
        Invoke-RevisionCheck @('-m','evidence_v21.qualify',$session)
    }
    Write-Host "Session log $log"
} catch {
    Write-Host $_
    exit 1
}
exit 0
