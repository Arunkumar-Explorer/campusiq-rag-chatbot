$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    python -m venv .venv
    if ($LASTEXITCODE) { throw "Install 64-bit Python 3.10 or 3.11 and try again." }
}
$hash = (Get-FileHash -LiteralPath requirements.txt).Hash
$stamp = ".venv\campusiq-dependencies.txt"
if (!(Test-Path -LiteralPath $stamp) -or (Get-Content -LiteralPath $stamp -Raw).Trim() -ne $hash) {
    & $python -m pip install --disable-pip-version-check --upgrade pip
    if ($LASTEXITCODE) { throw "pip setup failed. Check your connection." }
    & $python -m pip install --disable-pip-version-check -r requirements.txt
    if ($LASTEXITCODE) { throw "Dependency installation failed. See the error above." }
    Set-Content -LiteralPath $stamp -Value $hash
}
& $python -m streamlit run app.py
exit $LASTEXITCODE
