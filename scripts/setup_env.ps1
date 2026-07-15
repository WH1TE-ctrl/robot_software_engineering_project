# 在本交付包根目录创建 Windows 虚拟环境并安装依赖
# 用法：powershell -ExecutionPolicy Bypass -File scripts/setup_env.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root

Write-Host "Creating .venv in $Root ..."
if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

$pip = Join-Path $Root ".venv\Scripts\pip.exe"
$py  = Join-Path $Root ".venv\Scripts\python.exe"

& $py -m pip install --upgrade pip
& $pip install -r requirements.txt
& $pip install -r requirements-dev.txt

Write-Host ""
Write-Host "Optional RL dependencies:"
Write-Host "  .venv\Scripts\pip install -r requirements-rl.txt"
Write-Host ""
Write-Host "Verify:"
Write-Host "  .venv\Scripts\python -m pytest tests/unit -q --co"
