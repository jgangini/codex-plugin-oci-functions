$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
$previousAutoRefresh = $env:GRAPHIFY_NO_AUTO_REFRESH
try {
    $env:GRAPHIFY_NO_AUTO_REFRESH = '1'
    graphify update .
    if ($LASTEXITCODE) { throw 'Graphify update failed' }
    graphify export wiki --graph graphify-out/graph.json
    if ($LASTEXITCODE) { throw 'Graphify wiki export failed' }
    if (Test-Path '.sentrux/rules.toml') {
        sentrux check .
        if ($LASTEXITCODE) { throw 'Sentrux rules failed' }
    } else { Write-Host 'No repository Sentrux rules configured.' }
    sentrux gate .
    if ($LASTEXITCODE) { throw 'Sentrux regression' }
} finally {
    $env:GRAPHIFY_NO_AUTO_REFRESH = $previousAutoRefresh
    Pop-Location
}
