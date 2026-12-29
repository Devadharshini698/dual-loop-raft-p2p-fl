param([ValidateSet('execute','resume','summary','monitor','verify')][string]$Action='execute')
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$root=(Resolve-Path '..\..').Path
$py=Join-Path $root '.venv\Scripts\python.exe'
$env:TEMP=(Resolve-Path "$root\flower_native_temp").Path
$env:TMP=$env:TEMP
$env:TMPDIR=$env:TEMP
$runner='run_revision11_8b_batch.py'
if ($Action -in 'monitor','summary') {
    & $py -B $runner "--$Action"
    exit $LASTEXITCODE
}
$session=[guid]::NewGuid().ToString('N')
$log="results\revision11\11_8b\formal_evaluation\session-$session.txt"
function Invoke-CheckedPython([string[]]$Arguments) {
    & $py @Arguments | Tee-Object -FilePath $log -Append
    $code=$LASTEXITCODE
    "$Arguments exit $code" | Tee-Object -FilePath $log -Append
    if ($code -ne 0) { exit $code }
}
$policy='pytest_118b.ini'
$record=Get-Content -Raw 'results/revision11/11_8b/formal_evaluation/regression_policy_v2.json' | ConvertFrom-Json
foreach ($file in @($policy,'pytest.ini','run_formal118b.ps1')) {
    if ((Get-FileHash -Algorithm SHA256 $file).Hash -ne $record.files.$file) { throw "Verification file changed: $file" }
}
Invoke-CheckedPython @($runner,'--preflight')
if ($Action -eq 'verify') {
    Invoke-CheckedPython @('-m','pytest','-q','-p','no:cacheprovider',"--basetemp=$env:TEMP\standard_$session",'--tb=short')
}
Write-Host 'Strict project warnings. Four known dependency import notices documented in pytest_118b.ini.'
Invoke-CheckedPython @('-m','pytest','-q','-p','no:cacheprovider',"--basetemp=$env:TEMP\suite_$session",'--tb=short','-c',$policy)
if ($Action -eq 'verify') { exit 0 }
Invoke-CheckedPython @($runner,"--$Action")
Invoke-CheckedPython @($runner,'--summary')
exit 0
