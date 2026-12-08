# coma-facts-core 一键自检（Windows 入口，等价于 python verify.py）
# 用法：powershell -ExecutionPolicy Bypass -File .\verify.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Push-Location $root
try {
    python verify.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}
