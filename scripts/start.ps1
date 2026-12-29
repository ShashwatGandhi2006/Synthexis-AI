$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Python = Join-Path $Root '.venv\Scripts\python.exe'
$Runtime = Join-Path $Root 'storage\runtime'
$PidFile = Join-Path $Runtime 'server.json'
$Port = 8787
if ($env:SYNTHEXIS_PORT) { $Port = [int]$env:SYNTHEXIS_PORT }
$Url = "http://127.0.0.1:$Port"
function Ready {
  try { $r = Invoke-RestMethod "$Url/api/health" -TimeoutSec 8; return ($r.version -eq '1.0.0' -and $r.backend -eq 'online') } catch { return $false }
}
try {
    if (!(Test-Path $Python) -or !(Test-Path 'frontend\dist\index.html')) { throw 'Run setup.bat first.' }
    New-Item -ItemType Directory -Force $Runtime | Out-Null
    if (Test-Path $PidFile) {
        $Saved = Get-Content $PidFile -Raw | ConvertFrom-Json
        $Old = Get-Process -Id $Saved.pid -ErrorAction SilentlyContinue
        if ($Old -and $Old.StartTime.ToUniversalTime().Ticks.ToString() -eq $Saved.ticks) {
            $Url = "http://127.0.0.1:$($Saved.port)"
            if (Ready) { Start-Process $Url; exit 0 }
            throw 'Recorded server is still running but not ready. Run stop.bat and retry.'
        }
    }
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback,$Port)
    try { $listener.Start() } catch { throw "Port $Port is busy. Set SYNTHEXIS_PORT in PowerShell to another port." } finally { $listener.Stop() }
    if (Get-Command ollama -ErrorAction SilentlyContinue) {
        try { Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2 | Out-Null }
        catch { Start-Process ollama -ArgumentList 'serve' -WindowStyle Hidden }
    }
    $Out = Join-Path $Runtime 'server.log'
    $Err = Join-Path $Runtime 'server-error.log'
    $Proc = Start-Process -FilePath $Python -ArgumentList @('-m','uvicorn','backend.main:app','--host','127.0.0.1','--port',"$Port") -WorkingDirectory $Root -RedirectStandardOutput $Out -RedirectStandardError $Err -WindowStyle Hidden -PassThru
    @{pid=$Proc.Id;ticks=$Proc.StartTime.ToUniversalTime().Ticks.ToString();port=$Port} | ConvertTo-Json | Set-Content $PidFile
    $Deadline = (Get-Date).AddSeconds(45)
    while ((Get-Date) -lt $Deadline) {
        if (Ready) { Start-Process $Url; Write-Host "Synthexis AI ready at $Url" -ForegroundColor Green; exit 0 }
        if ($Proc.HasExited) { throw "Server exited. See $Err" }
        Start-Sleep -Seconds 1
    }
    throw "Server did not become ready. See $Err"
} catch { Write-Error $_; exit 1 }
