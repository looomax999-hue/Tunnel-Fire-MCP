param([string]$Python, [switch]$Online, [switch]$SkipRegister)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (!$Python) {
  $Python = @("$env:TUNNEL_APPS\Miniconda3\python.exe",'G:\Simulation\Apps\Miniconda3\python.exe', (Get-Command python.exe -ErrorAction SilentlyContinue).Source) | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
}
if (!$Python) {throw 'Provide -Python with the path of a CPython 3.14 x64 executable.'}
$opts = @('-I','setup_local.py')
if ($Online) {$opts += '--online'}
& $Python @opts
if ($LASTEXITCODE -ne 0) {throw 'Environment setup failed.'}
$venv = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $venv 'check.py'
if ($LASTEXITCODE -ne 0) {throw 'Health check failed.'}
if (!$SkipRegister) {
  & $venv -I register.py --apply
  if ($LASTEXITCODE -ne 0) {throw 'Local installation completed but registration failed.'}
}
