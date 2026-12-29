# Developer guide
Backend modules: store.py (SQLite), repository.py (import/index/graph), ai.py (Ollama context and repair), repair.py (isolated test verification), main.py (API). Add backend tests in tests/test_core.py. Use an independent SYNTHEXIS_DATA directory for experiments.

Frontend development: start FastAPI port 8787, run npm.cmd run dev from frontend; Vite proxies /api. Production: npm.cmd run build, then restart FastAPI to serve dist. No separate production frontend server is required.

Run backend tests: python -m unittest discover -s tests -v. Browser smoke is optional: pip install playwright, python -m playwright install chromium, start isolated backend (set SYNTHEXIS_DATA to a fresh directory first), then python tests/browser_smoke.py. It imports and deletes a demo. For a custom browser binary, set CHROMIUM_PATH. The smoke script expects Docker and Ollama offline for its fallback checks. Use setup-sandbox.bat and the Ledger example to test live Docker on Windows; install a local model and use AI Assistant to test real inference.
