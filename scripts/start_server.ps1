$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$env:OLLAMA_MODELS = Join-Path $Root "models\ollama"
$env:OLLAMA_HOST = "127.0.0.1:11435"
$env:OLLAMA_URL = "http://127.0.0.1:11435"
$env:OLLAMA_VULKAN = "0"

# Ensure dedicated Ollama is running
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:11435/api/tags" -TimeoutSec 2 | Out-Null
} catch {
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 3
}

& (Join-Path $Root ".venv\Scripts\uvicorn.exe") app:app --app-dir (Join-Path $Root "server") --host 127.0.0.1 --port 8765
