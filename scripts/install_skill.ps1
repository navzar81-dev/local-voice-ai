$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$SkillSrc = Join-Path $Root "SKILL.md"

$Targets = @(
    "$env:USERPROFILE\.gemini\config\skills\local-voice-ai",
    "$env:USERPROFILE\.claude\skills\local-voice-ai",
    "$env:USERPROFILE\.cursor\skills\local-voice-ai",
    "$env:USERPROFILE\.agents\skills\local-voice-ai"
)

foreach ($dir in $Targets) {
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    Copy-Item -Force $SkillSrc (Join-Path $dir "SKILL.md")
    Write-Host "Installed skill -> $dir\SKILL.md"
}
