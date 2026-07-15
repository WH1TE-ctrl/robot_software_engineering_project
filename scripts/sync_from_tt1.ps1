# 从上级 tt1 仓库同步完整交付包（Windows PowerShell）
# 用法：在 robot_software_engineering_project 根目录执行
#   powershell -ExecutionPolicy Bypass -File scripts/sync_from_tt1.ps1

$ErrorActionPreference = "Stop"
$Pkg  = Split-Path $PSScriptRoot -Parent
$Src  = Split-Path $Pkg -Parent

Write-Host "Sync tt1 -> robot_software_engineering_project"
Write-Host "  Source: $Src"
Write-Host "  Target: $Pkg"

$dirs = @(
    "common",
    "project3_kick_control",
    "tests",
    "scripts"
)
foreach ($d in $dirs) {
    $from = Join-Path $Src $d
    $to   = Join-Path $Pkg $d
    if (Test-Path $from) {
        robocopy $from $to /E /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
        Write-Host "  [OK] $d/"
    }
}

# outputs（含 videos、figures、logs、reports）
robocopy (Join-Path $Src "outputs") (Join-Path $Pkg "outputs") /E /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
Write-Host "  [OK] outputs/ (含视频)"

# 依赖与配置
$files = @(
    "requirements.txt",
    "requirements-dev.txt",
    "requirements-rl.txt",
    "pyproject.toml"
)
foreach ($f in $files) {
    Copy-Item -Force (Join-Path $Src $f) (Join-Path $Pkg $f)
    Write-Host "  [OK] $f"
}

# assets（T1 mesh，若存在）
if (Test-Path (Join-Path $Src "assets")) {
    robocopy (Join-Path $Src "assets") (Join-Path $Pkg "assets") /E /NFL /NDL /NJH /NJS /nc /ns /np | Out-Null
    Write-Host "  [OK] assets/"
}

# 演示材料
$demo = Join-Path $Pkg "演示材料"
New-Item -ItemType Directory -Force -Path $demo | Out-Null
$pptCandidates = Get-ChildItem (Join-Path $Src "docs") -Filter "*答辩*PPT*.pptx" -File -ErrorAction SilentlyContinue
foreach ($p in $pptCandidates) {
    Copy-Item -Force $p.FullName (Join-Path $demo $p.Name)
    Write-Host "  [OK] 演示材料/$($p.Name)"
}
$docx = Join-Path $Src "docs\Booster_T1_踢球控制系统_完整项目报告.docx"
if (Test-Path $docx) {
    Copy-Item -Force $docx (Join-Path $demo "Booster_T1_踢球控制系统_完整项目报告.docx")
    Write-Host "  [OK] 演示材料/完整项目报告.docx"
}

Write-Host "Sync complete."
