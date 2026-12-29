param(
    [ValidateSet('verify','development','prepare','execute','status','pause','resume','summary')]
    [string]$Action = 'verify',
    [string]$Review
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$root = (Resolve-Path '..\..').Path
$py = (Resolve-Path "$root\.venv\Scripts\python.exe").Path
$env:TEMP = (Resolve-Path "$root\flower_native_temp").Path
$env:TMP = $env:TEMP
$env:TMPDIR = $env:TEMP
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:X33_SESSION = [guid]::NewGuid().ToString('N')
$logRoot = "$PSScriptRoot\work\x33\batch\logs"
if ($Action -in @('status','pause','summary')) {
    & $py -B -m mr33.batch $Action
    exit $LASTEXITCODE
}
if ($Action -eq 'prepare') { $Action = 'development' }
$cmd = @('-B','-u','-m','mr33.batch',$Action)
if ($Action -in @('execute','resume')) {
    $q = "$PSScriptRoot\work\x33\batch\development\qualified.json"
    if ($Review -cnotmatch '^[a-f0-9]{64}$' -or !(Test-Path -LiteralPath $q) -or
        (Get-FileHash -LiteralPath $q -Algorithm SHA256).Hash -ne $Review) {
        throw 'Stop. Supply the reviewed development SHA-256 with -Review.'
    }
    $cmd += @('--review',$Review)
}
[void][System.IO.Directory]::CreateDirectory($logRoot)
$prefix = "$logRoot\$env:X33_SESSION"
Write-Host "Session $env:X33_SESSION"
function Invoke-QualificationStage([string]$Stage,[string[]]$Arguments) {
    $log = "$prefix-$Stage.txt"
    "$py $Arguments" | Out-File -LiteralPath $log -NoClobber
    & $py @Arguments | Tee-Object -FilePath $log -Append
    $code = $LASTEXITCODE
    "exit $code" | Tee-Object -FilePath $log -Append
    if ($code -ne 0) { throw "Stopped, inspect $log" }
}
$files = @(Get-ChildItem -LiteralPath src -Recurse -File -Filter '*.py' | ForEach-Object { $_.FullName })
$wc = Join-Path $env:ProgramFiles 'Git\usr\bin\wc.exe'
& $wc -l @files | Out-File -LiteralPath "$prefix-loc.txt" -NoClobber
if ($LASTEXITCODE -ne 0) { throw 'wc failed' }
Invoke-QualificationStage inputs @('-B','-c','from mr33.prepare import frozen, budgets; budgets(); print(frozen())')
$base = @('-B','-m','pytest','-q','-p','no:cacheprovider','--tb=short')
$strict = @('-c','pytest_118b.ini')
$focus = @('tests/integration/test_mr3a.py','tests/integration/test_mr31.py','tests/integration/test_mr32.py','tests/integration/test_mr33.py')
Invoke-QualificationStage focused ($base + $strict + $focus)
foreach ($stage in 'standard','strict') {
    $params = $base + @("--basetemp=$env:TEMP\x33_$stage$env:X33_SESSION")
    if ($stage -eq 'strict') { $params += $strict }
    Invoke-QualificationStage $stage $params
    $hits = Select-String -LiteralPath "$prefix-$stage.txt" -Pattern '^(\d+) passed in '
    if (@($hits).Count -ne 1) { throw 'Full clean regression summary required' }
    $count = [int]$hits.Matches[0].Groups[1].Value
    if ($count -le 543 -or ($stage -eq 'strict' -and $standard -ne $count)) { throw 'Regression count mismatch' }
    $standard = $count
}
Invoke-QualificationStage $Action $cmd
exit 0
