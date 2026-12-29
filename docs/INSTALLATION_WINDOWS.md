# Windows installation

Use the batch files at the project root. You may keep Synthexis AI separate from your other projects; it defaults to port 8787 instead of 8000/5173.

## Before setup
- Python 3.11 or 3.12 (with PATH or the py launcher).
- Node.js 20.19+ or newer LTS, npm.
- Git for Windows.
- Ollama (optional for deterministic source search; required for AI). Open Ollama and run `ollama list` in PowerShell. If no coding model is installed, run `ollama pull qwen2.5-coder:3b`. Your existing 7B model can be used, but 3B is typically lighter.
- Docker Desktop in Linux container mode (optional for analysis, mandatory for untrusted execution). Start it and wait for the engine to be ready.

## Run
Extract the complete ZIP; do not double-click batch files inside a compressed folder. Run setup.bat once. Internet is needed for dependencies and container images. The script checks errors; its output remains open. If setup finishes, double-click start.bat. The app launches your default browser at http://127.0.0.1:8787. On subsequent launches only start.bat is necessary. Ollama startup is attempted if installed; Docker Desktop must be started manually.

Run setup-sandbox.bat if Docker was offline during initial setup. Run verify.bat to check your installation. Stop.bat stops only the recorded matching server process. It does not stop shared Ollama/Docker services. Keep your project folder private because storage contains source code.

## Troubleshooting
- Missing Python/npm/Git: install the corresponding tool, reopen PowerShell, then rerun setup.
- Port 8787 already used: open PowerShell in extracted folder, set `$env:SYNTHEXIS_PORT = '8788'` then run `.\start.bat`.
- Browser does not open: inspect storage/runtime/server-error.log; run start.bat again after stop.bat.
- Ollama offline: open Ollama, run `ollama list`, refresh Settings. AI queries take time on CPU. Deterministic source search still works.
- Docker offline: open Docker Desktop, check `docker info`, run setup-sandbox.bat. Do not bypass isolation.
- Missing project dependencies: sandbox images intentionally contain only Python+pytest or Node. Projects with additional packages need separately prepared trusted images; unsupported results are not verification.
- ZIP/folder rejected: maximum 30 MB, 2,500 retained files, 512 KB per file; browser multipart may have lower count limits. Large files, excluded folders and common secret files are omitted.
- To reinstall dependencies: rerun setup.bat. Existing storage is preserved.
