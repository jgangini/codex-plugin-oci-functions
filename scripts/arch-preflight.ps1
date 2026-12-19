$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    sentrux gate --save .
    if ($LASTEXITCODE) { throw 'Sentrux baseline failed' }
    if (Test-Path '.sentrux/rules.toml') {
        sentrux check .
        if ($LASTEXITCODE) { throw 'Sentrux rules failed' }
    } else { Write-Host 'No repository Sentrux rules configured.' }
} finally { Pop-Location }
