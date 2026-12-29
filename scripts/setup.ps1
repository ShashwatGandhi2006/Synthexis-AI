$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
function Run($Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}
try {
    Write-Host 'Synthexis AI | First-time setup' -ForegroundColor Cyan
    if (!(Get-Command git -ErrorAction SilentlyContinue)) { throw 'Install Git for Windows first.' }
    if (!(Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw 'Install Node.js 20+ LTS first.' }
    if (!(Test-Path '.venv\Scripts\python.exe')) {
        if (Get-Command py -ErrorAction SilentlyContinue) { Run 'py' @('-3','-m','venv','.venv') }
        elseif (Get-Command python -ErrorAction SilentlyContinue) { Run 'python' @('-m','venv','.venv') }
        else { throw 'Install Python 3.11 or 3.12 first.' }
    }
    $Python = Join-Path $Root '.venv\Scripts\python.exe'
    Run $Python @('-c','import sys; assert sys.version_info >= (3,11), "Python 3.11+ required"')
    Run $Python @('-m','pip','install','-r','backend/requirements.txt')
    Push-Location frontend
    try { Run 'npm.cmd' @('ci','--no-audit','--no-fund'); Run 'npm.cmd' @('run','build') } finally { Pop-Location }
    Run $Python @('-c','from backend.store import DB; print(DB)')
    if (Get-Command ollama -ErrorAction SilentlyContinue) {
        Write-Host 'Ollama detected. Installed models:'
        & ollama list
        if ($LASTEXITCODE -ne 0) { Write-Warning 'Start Ollama before using AI.' }
    } else { Write-Warning 'Ollama not found. Static analysis works; AI features require Ollama.' }
    if (Get-Command docker -ErrorAction SilentlyContinue) {
        & docker info --format '{{.ServerVersion}}' 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Host 'Docker is available. Building sandbox images (requires internet on first setup).'
            try { & (Join-Path $PSScriptRoot 'sandbox.ps1') } catch { Write-Warning ('Sandbox build failed: '+$_.Exception.Message+'; run setup-sandbox.bat later.') }
        } else { Write-Warning 'Docker Desktop is not running. Start it, then run setup-sandbox.bat.' }
    } else { Write-Warning 'Docker not found. Test execution is disabled.' }
    Run $Python @('-m','unittest','discover','-s','tests','-v')
    Write-Host 'Setup finished. Double-click start.bat.' -ForegroundColor Green
} catch { Write-Error $_; exit 1 }

