# Refresh the video list and publish it (GitHub Pages). Run by the scheduled task.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = "1"
python update.py
if ($LASTEXITCODE -ne 0) { Write-Output "update.py reported a failed channel; keeping the previous list for it" }
git add docs/videos.json
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) {
    git commit -m "Update video list" | Out-Null
    git push origin main
}
