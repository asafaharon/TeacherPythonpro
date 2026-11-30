# Runs the whole test suite: unit/API tests with coverage, then browser E2E tests.
#
#   .\run_tests.ps1             # unit + coverage + e2e
#   .\run_tests.ps1 -SkipE2E    # unit + coverage only
#   .\run_tests.ps1 -Install    # first install dev deps and the Playwright browser
#
# Reports: reports\coverage\index.html (coverage), reports\a11y-report.md (accessibility).
# No real OpenAI calls are made: unit tests use in-process fakes, E2E runs the server
# with E2E_FAKE_OPENAI=1.
param(
    [switch]$SkipE2E,
    [switch]$Install
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "No .venv found. Create it first: python -m venv .venv" -ForegroundColor Red
    exit 1
}

if ($Install) {
    & $py -m pip install -r requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $py -m playwright install chromium
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "`n=== Unit and API tests (with coverage) ===" -ForegroundColor Cyan
& $py -m pytest --cov=services --cov=routers --cov=main --cov-report=term --cov-report=html:reports/coverage
$unitExit = $LASTEXITCODE

$e2eExit = 0
if (-not $SkipE2E) {
    Write-Host "`n=== Browser end-to-end tests (Playwright) ===" -ForegroundColor Cyan
    & $py -m pytest -m e2e tests/e2e
    $e2eExit = $LASTEXITCODE
}

Write-Host "`n=== Summary ===" -ForegroundColor Cyan
Write-Host ("Unit/API : " + $(if ($unitExit -eq 0) { "PASSED" } else { "FAILED ($unitExit)" }))
if ($SkipE2E) {
    Write-Host "E2E      : skipped"
} else {
    Write-Host ("E2E      : " + $(if ($e2eExit -eq 0) { "PASSED" } else { "FAILED ($e2eExit)" }))
}
Write-Host "Coverage : reports\coverage\index.html"
Write-Host "A11y     : reports\a11y-report.md"

if ($unitExit -ne 0) { exit $unitExit }
exit $e2eExit
