param([ValidateSet('verify','execute','resume','pause','status','summary')][string]$Action='verify')
$env:MR_REVIEW='08dbf9b96937e1e217bfda9abec9831a2d7581713a1ed1524953266ae91bd203'
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$root=(Resolve-Path '..\..').Path
$py="$root\.venv\Scripts\python.exe"
$env:TEMP=(Resolve-Path "$root\flower_native_temp").Path
$env:TMP=$env:TEMP
$env:TMPDIR=$env:TEMP
$session=[guid]::NewGuid().ToString('N')
$index="$PSScriptRoot\results\revision11\11_8b\mr3a"
$dest="$PSScriptRoot\work\mr3\mr"
if ($Action -eq 'pause') {
    New-Item -ItemType File -Path "$dest\pause"
    exit 0
}
if ($Action -in @('summary','status')) {
    & $py -B -m mr32.continuation $Action
    exit $LASTEXITCODE
}
function Invoke-CheckedStage([string]$Stage,[string[]]$Arguments) {
    $log="$index\$session-$Stage.txt"
    "$py $Arguments" | Out-File $log
    & $py @Arguments | Tee-Object -FilePath $log -Append
    $code=$LASTEXITCODE
    "exit $code" | Tee-Object -FilePath $log -Append
    if ($code -ne 0) { throw "Stopped, inspect $log" }
}
Write-Host "Session $session"
$files=@(Get-ChildItem -LiteralPath src -Recurse -Filter '*.py' -File | ForEach-Object { $_.FullName })
$wc=Join-Path $env:ProgramFiles 'Git\usr\bin\wc.exe'
& $wc -l @files | Out-File "$index\$session-loc.txt"
if ($LASTEXITCODE -ne 0) { throw 'wc failed' }
& $py -c "import ast,pathlib; files=list(pathlib.Path('src').rglob('*.py')); assert files and max(len(p.read_bytes().splitlines()) for p in files)<250 and max(n.end_lineno-n.lineno+1 for p in files for n in ast.walk(ast.parse(p.read_text(encoding='utf-8-sig'))) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)))<45"
if ($LASTEXITCODE -ne 0) { throw 'Source budget failed' }
Invoke-CheckedStage focused @('-m','pytest','-q','-p','no:cacheprovider','tests/integration/test_mr3a.py','tests/integration/test_mr31.py','tests/integration/test_mr32.py','-c','pytest_118b.ini')
foreach ($stage in 'standard','strict') {
    $params=@('-m','pytest','-q','-p','no:cacheprovider',"--basetemp=$env:TEMP\mr32_$stage$session",'--tb=short')
    if ($stage -eq 'strict') { $params+=@('-c','pytest_118b.ini') }
    Invoke-CheckedStage $stage $params
    $result=Select-String -Path "$index\$session-$stage.txt" -Pattern '^(\d+) passed in '
    if (@($result).Count -ne 1) { throw 'A complete clean regression summary is required.' }
    $count=[int]$result.Matches[0].Groups[1].Value
    if ($count -lt 538 -or ($stage -eq 'strict' -and $standard -ne $count)) { throw 'Check regression counts.' }
    $standard=$count
}
if ($Action -eq 'resume' -and (Test-Path "$dest\pause")) {
    Rename-Item -LiteralPath "$dest\pause" -NewName "pause-resumed-$session"
}
$env:MR_SESSION=$session
Invoke-CheckedStage $Action @('-B','-u','-m','mr32.continuation',$Action)
exit 0
