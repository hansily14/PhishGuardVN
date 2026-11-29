$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path (Split-Path $PSScriptRoot -Parent) '.venv312\Scripts\python.exe'
if (!(Test-Path $python)) { $python = Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) '.venv312\Scripts\python.exe' }
if (!(Test-Path $python)) { $python = Join-Path $PSScriptRoot '.venv312\Scripts\python.exe' }
if (!(Test-Path $python)) { throw 'Không tìm thấy Python .venv312' }
& $python scripts\complete_research.py text --csv data\reviewed\text_3class_labeled.csv --test-only --out research_completion_weighted --batch 4
if ($LASTEXITCODE -ne 0) { throw 'Text Test chưa hoàn tất.' }
& $python scripts\complete_research.py se --csv data\reviewed\se_gold_labeled.csv --test-only --out research_completion_se --batch 4
if ($LASTEXITCODE -ne 0) { throw 'SE Test chưa hoàn tất.' }
& $python scripts\generate_core_summary.py
