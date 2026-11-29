
$ErrorActionPreference = "Stop"

# Project root
$ROOT = $PSScriptRoot
Set-Location $ROOT

# Find Python virtual environment
$PYTHON = Join-Path $ROOT "..\.venv312\Scripts\python.exe"

if (-not (Test-Path $PYTHON)) {
    $PYTHON = Join-Path $ROOT ".venv312\Scripts\python.exe"
}

if (-not (Test-Path $PYTHON)) {
    throw "Python .venv312 not found."
}

$SCRIPT = Join-Path $ROOT "scripts\complete_research.py"

if (-not (Test-Path $SCRIPT)) {
    throw "Missing scripts\complete_research.py"
}

$TEXT_DATA = Join-Path $ROOT "data\reviewed\text_3class_labeled.csv"
$SE_DATA = Join-Path $ROOT "data\reviewed\se_gold_labeled.csv"

if (-not (Test-Path $TEXT_DATA)) {
    throw "Missing text_3class_labeled.csv"
}

if (-not (Test-Path $SE_DATA)) {
    throw "Missing se_gold_labeled.csv"
}

Write-Host "=== TRAIN XLM-ROBERTA TEXT 3 CLASS ==="

& $PYTHON $SCRIPT text `
    --csv $TEXT_DATA `
    --train `
    --text-loss weighted `
    --out research_completion_weighted `
    --epochs 4 `
    --batch 4

if ($LASTEXITCODE -ne 0) {
    throw "Text training failed."
}

Write-Host "=== TRAIN SOCIAL ENGINEERING 6 LABELS ==="

& $PYTHON $SCRIPT se `
    --csv $SE_DATA `
    --train `
    --out research_completion_se

if ($LASTEXITCODE -ne 0) {
    throw "Social Engineering training failed."
}

Write-Host "=== TRAINING COMPLETED ==="
Write-Host "Validation results saved."
Write-Host "Test has not been evaluated."
