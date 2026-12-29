# Synthexis AI
**Intelligence Meets Engineering.** | v1.0 | Developed by Shashwat Gandhi

A local-first repository intelligence and evidence-based repair workbench. Import a managed copy of a project, navigate exact source locations, inspect dependency links, run static analysis, trace change impact, ask a local model questions, propose competing repairs, and verify them in Docker before approving changes.

## Start on Windows
1. Extract the ZIP to a normal writable folder, e.g. `C:\Users\YourName\projects\SynthexisAI`.
2. Install Python 3.11/3.12, Node.js 20.19+ or 22 LTS, and Git for Windows if missing. Start Docker Desktop in Linux-container mode if you want test execution. Install/start Ollama for AI answers; existing local coding models are detected automatically.
3. Double-click **setup.bat**. First setup downloads free software dependencies and builds the frontend; when Docker is running it also builds sandbox images. Read the output. If Docker was offline, start it and double-click **setup-sandbox.bat** later.
4. Double-click **start.bat**. Wait for the browser to open **http://127.0.0.1:8787**.
5. Click **Try Ledger demo**, or import a ZIP, folder, or public GitHub repository.
6. Double-click **stop.bat** to stop the managed backend. Start it again with start.bat.

No paid API, dedicated GPU, manual source-file creation, or cloud hosting is required. Initial setup needs internet; core source search and indexing work offline once installed. AI needs a running Ollama model; sandbox verification needs Docker and the images.

## Quick demo
- **Workspace:** search for `def total_with_tax` and click the result (ledger.py:2).
- **Software DNA:** see invoice.py and tests/test_ledger.py depend on ledger.py; double-click nodes.
- **Impact Simulator:** select ledger.py, enter total_with_tax; inspect affected files/tests.
- **AI Assistant:** ask "Where is total_with_tax defined?" or "Explain line 2 of ledger.py". With Ollama offline, matching source evidence still appears.
- **Testing Lab:** run Python tests. Ledger contains a deliberate tax calculation bug; the baseline should fail when the sandbox is working.
- **Repair Studio:** select ledger.py and describe the tax calculation. Generate a candidate with Ollama or choose Manual candidate and change `amount - amount * tax_rate` to `amount + amount * tax_rate`. Verify, review the diff and approve only if the status is verified against available tests. Generate another candidate to compare the ranking. The original project is never edited; changes apply to the managed copy.
- **Time Machine:** restore the earlier initial snapshot if desired.

## Architecture
```mermaid
flowchart LR
  UI[React / TypeScript / Monaco / React Flow] --> API[FastAPI local API]
  API --> DB[(SQLite)]
  API --> INDEX[Source indexing and static analysis]
  INDEX --> GRAPH[Dependency and reverse impact graph]
  API --> AI[Local Ollama]
  INDEX --> AI
  API --> REPAIR[Candidate and verification pipeline]
  REPAIR --> DOCKER[Restricted Docker containers]
  REPAIR --> GIT[Managed Git snapshots]
```

The compiled React application is served directly from FastAPI at port 8787. There is no need to run a second development server or configure CORS for normal use. The API reference is at /docs (Swagger assets may require internet). Local data is in storage/; deleting a project removes only its managed copy and records.

## Design decisions and scope
This is a functioning first release, not a claim of guaranteed production safety or complete support for every language. Python has AST parsing; JavaScript/TypeScript uses heuristic import and symbol extraction. Other supported text files can be searched and viewed. Ruff runs in isolated configuration when installed. Secret scanning is heuristic, not exhaustive; do not import sensitive repositories without reviewing the files. Baseline and candidate execution require Docker; tests are held constant at the file level, but malicious or incomplete tests cannot prove correctness. The tool is for authorized local repositories and is not a public multi-user service.

Read [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) for precise feature boundaries and [TEST_RESULTS.md](TEST_RESULTS.md) for actual verification results. AI and Docker require validation on your laptop.

## Manual PowerShell alternative
```powershell
cd "$env:USERPROFILE\projects\SynthexisAI"
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd frontend
npm.cmd ci
npm.cmd run build
cd ..
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8787
```
Open http://127.0.0.1:8787 in your browser. Ctrl+C stops a manually launched server. If Ollama has no model, use `ollama pull qwen2.5-coder:3b`, then `ollama list`. The default is auto-selected from installed models; existing qwen2.5-coder:7b-instruct or qwen3.5:4b can be selected in Settings if present. For sandbox setup, run Docker Desktop first, then setup-sandbox.bat.

## Verification
Run verify.bat (backend unittest suite and frontend TypeScript/Vite build). For browser smoke tests, install Playwright separately, start an isolated instance and run tests/browser_smoke.py; see docs/DEVELOPER_GUIDE.md.

## GitHub
Create an empty private/public repository called Synthexis-AI on your own account. From project root:
```powershell
git init
git add .
git commit -m "Initial Synthexis AI release"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/Synthexis-AI.git
git push -u origin main
```
Review files before pushing; storage, credentials, generated dependencies and ZIP archives are ignored. No remote changes are performed by this application.

## Safety
Local single-user only. Do not expose the API or Docker runner to the public Internet. See SECURITY.md and docs/SECURITY_MODEL.md.

## Actual application screenshots
![Dashboard](docs/screenshots/dashboard.png)
![Source workspace](docs/screenshots/workspace.png)
![Dependency graph](docs/screenshots/software-dna.png)
