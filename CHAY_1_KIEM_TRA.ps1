$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path (Split-Path $PSScriptRoot -Parent) '.venv312\Scripts\python.exe'
if (!(Test-Path $python)) { $python = Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) '.venv312\Scripts\python.exe' }
if (!(Test-Path $python)) { $python = Join-Path $PSScriptRoot '.venv312\Scripts\python.exe' }
if (!(Test-Path $python)) { throw 'Không tìm thấy .venv312. Chạy thủ công bằng Python của môi trường dự án.' }
& $python scripts\audit_core.py
if ($LASTEXITCODE -ne 0) { throw 'Kiểm tra dữ liệu thất bại.' }
