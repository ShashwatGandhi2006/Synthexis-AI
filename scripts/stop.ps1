$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $Root 'storage\runtime\server.json'
if (!(Test-Path $PidFile)) { Write-Host 'No managed Synthexis server recorded.'; exit 0 }
$Saved = Get-Content $PidFile -Raw | ConvertFrom-Json
$Proc = Get-Process -Id $Saved.pid -ErrorAction SilentlyContinue
if ($Proc -and $Proc.StartTime.ToUniversalTime().Ticks.ToString() -eq $Saved.ticks) {
    & taskkill.exe /PID $Proc.Id /T /F
    if ($LASTEXITCODE -ne 0) { throw 'Could not stop the recorded server process tree.' }
    Write-Host 'Synthexis AI stopped.'
} else { Write-Host 'Server is already stopped. No unrelated processes were terminated.' }
Remove-Item $PidFile
