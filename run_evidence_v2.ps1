param([ValidateSet('verify','development','execute','resume','monitor','summary','plan')][string]$Action='verify')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$root=(Resolve-Path '..\..').Path
$py="$root\.venv\Scripts\python.exe"
$env:TEMP=(Resolve-Path "$root\flower_native_temp").Path
$env:TMP=$env:TEMP
$env:TMPDIR=$env:TEMP
$runtime=(Resolve-Path 'work\ev2').Path
$batch='run_revision11_8b_batch.py'
if ($Action -in 'monitor','plan','summary') {
    Push-Location $runtime
    try { & $py -B $batch "--$Action" } finally { Pop-Location }
    exit $LASTEXITCODE
}
$session=[guid]::NewGuid().ToString('N')
$path="$PSScriptRoot\results\revision11\11_8b\instrumentation_v2"
$log="$path\$session.txt"
function Invoke-EvidenceCheck([string[]]$Arguments) {
    & $py @Arguments | Tee-Object -FilePath $log -Append
    $code=$LASTEXITCODE
    "$Arguments exit $code" | Tee-Object -FilePath $log -Append
    if ($code -ne 0) { throw "Stopped with exit $code. See $log" }
}
try {
    Invoke-EvidenceCheck @('evidence_v2/build.py')
    if ($Action -in 'verify','development') {
        Invoke-EvidenceCheck @('-m','pytest','-q','-p','no:cacheprovider',"--basetemp=$env:TEMP\v2std_$session",'--tb=short')
        Invoke-EvidenceCheck @('-m','pytest','-q','-p','no:cacheprovider',"--basetemp=$env:TEMP\v2strict_$session",'--tb=short','-c','pytest_118b.ini')
    }
    Push-Location $runtime
    try {
        Invoke-EvidenceCheck @($batch,'--preflight')
        if ($Action -ne 'verify') { Invoke-EvidenceCheck @($batch,"--$Action") }
    } finally { Pop-Location }
    if ($Action -eq 'development') {
        Invoke-EvidenceCheck @('evidence_v2/qualify.py',$session)
    }
} catch {
    Write-Host $_
    exit 1
}
exit 0
