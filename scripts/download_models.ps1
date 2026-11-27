$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$ModelsDir = Join-Path $Root "models"
$KokoroDir = Join-Path $ModelsDir "kokoro"
$WhisperDir = Join-Path $ModelsDir "whisper"
$OllamaDir = Join-Path $ModelsDir "ollama"

New-Item -ItemType Directory -Force -Path $KokoroDir, $WhisperDir, $OllamaDir | Out-Null

# 1. Kokoro-82M ONNX model & voices
$KokoroModel = Join-Path $KokoroDir "kokoro-v1.0.onnx"
$KokoroVoices = Join-Path $KokoroDir "voices-v1.0.bin"

if (-not (Test-Path $KokoroModel)) {
    Write-Host "Downloading kokoro-v1.0.onnx..."
    Invoke-WebRequest -Uri "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx" -OutFile $KokoroModel
}
if (-not (Test-Path $KokoroVoices)) {
    Write-Host "Downloading voices-v1.0.bin..."
    Invoke-WebRequest -Uri "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin" -OutFile $KokoroVoices
}

# 2. Pre-cache faster-whisper base.en model
Write-Host "Caching faster-whisper base.en..."
& (Join-Path $Root ".venv\Scripts\python.exe") -c "from faster_whisper import WhisperModel; WhisperModel('base.en', device='cpu', compute_type='int8', download_root=r'$WhisperDir'); print('Whisper base.en ready')"

# 3. Ensure dedicated Ollama instance is running with local models directory & pull qwen2.5:1.5b
$env:OLLAMA_MODELS = $OllamaDir
$env:OLLAMA_HOST = "127.0.0.1:11435"
$env:OLLAMA_VULKAN = "0"
$ollamaRunning = $false
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:11435/api/tags" -TimeoutSec 2 | Out-Null
    $ollamaRunning = $true
} catch {}

if (-not $ollamaRunning) {
    Write-Host "Starting Ollama serve on 127.0.0.1:11435 with OLLAMA_MODELS=$OllamaDir..."
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 3
}

Write-Host "Pulling qwen2.5:1.5b via Ollama..."
ollama pull qwen2.5:1.5b
if ($LASTEXITCODE -ne 0) { throw "ollama pull failed with exit code $LASTEXITCODE" }
Write-Host "All offline models downloaded and ready!"
