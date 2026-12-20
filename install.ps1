$ErrorActionPreference = "Stop"

$RepoDir = $PSScriptRoot
Write-Host "Installing NodeLang from: $RepoDir"

python -m pip install -e $RepoDir --no-build-isolation --no-deps
if ($LASTEXITCODE -ne 0) {
    Write-Host "Retrying editable install with build dependencies..."
    python -m pip install -e $RepoDir
    if ($LASTEXITCODE -ne 0) {
        throw "pip install failed with exit code $LASTEXITCODE"
    }
}

python -m nodelang install-shell
if ($LASTEXITCODE -ne 0) {
    throw "nodelang install-shell failed with exit code $LASTEXITCODE"
}

Write-Host ""
Write-Host "Done! Open a new terminal (or run: . `$PROFILE), then test:"
Write-Host "  node examples/cube.node"
Write-Host "  node -v"
