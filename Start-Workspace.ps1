param([switch]$WithAI)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
function Assert-WorkspaceStep {
    if ($LASTEXITCODE -ne 0) { throw "Workspace setup failed. Review the output above." }
}
docker info --format '{{.ServerVersion}}'
Assert-WorkspaceStep
if (Get-Command py -ErrorAction SilentlyContinue) { $python = 'py' } else { $python = 'python' }
if ($WithAI) {
    & $python tools/configure.py --ai
    Assert-WorkspaceStep
    if (-not (Select-String -Path .env -Pattern '^LLM_URL=.+')) {
        $settings = (Get-Content -LiteralPath .env) -replace '^LLM_URL=$','LLM_URL=http://ollama:11434'
        Set-Content -LiteralPath .env -Value $settings -Encoding ascii
    }
    docker compose --profile ai up -d ollama
    Assert-WorkspaceStep
    docker compose --profile ai exec -T ollama ollama pull qwen2.5:1.5b
    Assert-WorkspaceStep
} else {
    & $python tools/configure.py
    Assert-WorkspaceStep
}
docker compose up --build -d
Assert-WorkspaceStep
docker compose exec -T api python -c "from tools.synthetic import generate; from pathlib import Path; generate(Path('/tmp/samples'))"
Assert-WorkspaceStep
New-Item -ItemType Directory -Path tmp/synthetic -Force | Out-Null
docker compose cp api:/tmp/samples/. ./tmp/synthetic/
Assert-WorkspaceStep
Start-Process 'http://localhost:8080'
