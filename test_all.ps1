$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
foreach ($test in 'check','verify','verify_v2','verify_v3','verify_v4') {
    $opts=@('-u',"$test.py")
    if ($test -eq 'check') {$opts+='--full'}
    & $py @opts
    if ($LASTEXITCODE -ne 0) {throw "Failed: $test"}
}
Write-Output 'ALL TESTS PASSED'
