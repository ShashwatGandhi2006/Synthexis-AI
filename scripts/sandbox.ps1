$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
& docker info --format '{{.ServerVersion}}'
if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop first.' }
& docker build -t synthexis-python:1.0 -f sandbox/Dockerfile.python sandbox
if ($LASTEXITCODE -ne 0) { throw 'Python sandbox build failed.' }
& docker build -t synthexis-node:1.0 -f sandbox/Dockerfile.node sandbox
if ($LASTEXITCODE -ne 0) { throw 'Node sandbox build failed.' }
Write-Host 'Sandbox images built successfully.' -ForegroundColor Green
