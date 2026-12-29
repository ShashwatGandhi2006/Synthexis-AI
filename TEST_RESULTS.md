# Test results — v1.0

Validation performed on Linux with Python 3.12 and Node.js 24. A clean temporary Python virtual environment installed the pinned direct requirements successfully (FastAPI 0.115.12, Uvicorn 0.34.2, python-multipart 0.0.20, Ruff 0.11.13, httpx 0.28.1).

| Check | Actual result |
|---|---|
| `python -m compileall -q backend` | Pass |
| `pip install -r backend/requirements.txt` in fresh venv | Pass |
| `python -m unittest discover -s tests -v` in fresh venv | 18 passed, 0 failed |
| `npm install --no-audit --no-fund` | Pass; lockfile produced |
| `npm run build` | Pass (TypeScript and Vite); Vite reports large Monaco bundle warning |
| FastAPI server startup with built frontend | Pass |
| `CHROMIUM_PATH=/tmp/chromium python tests/browser_smoke.py` | Pass in headless Chromium with pinned backend |
| Original trusted Ledger demo, `python -B -m unittest discover -s tests -v` | 3 tests, 2 deliberate failures |
| Same demo after changing subtraction to addition in disposable copy | 3 tests, 3 passed |
| Actual local Ollama inference | Not run: Ollama unavailable in this environment |
| Actual Docker baseline/patch execution | Not run: Docker unavailable in this environment |
| Windows batch scripts | Not run: Linux environment |
| Public GitHub archive network import | Route implemented; live network import not verified here |

## Automated core tests
```
test_archive_traversal (test_core.CoreTests.test_archive_traversal) ... ok
test_candidate_and_confirmation (test_core.CoreTests.test_candidate_and_confirmation) ... ok
test_chat_offline (test_core.CoreTests.test_chat_offline) ... ok
test_cycle (test_core.CoreTests.test_cycle) ... ok
test_docker_unavailable (test_core.CoreTests.test_docker_unavailable) ... ok
test_embedding_fallback_orchestration (test_core.CoreTests.test_embedding_fallback_orchestration) ... ok
test_exact_source (test_core.CoreTests.test_exact_source) ... ok
test_explicit_line_lookup (test_core.CoreTests.test_explicit_line_lookup) ... ok
test_folder_upload (test_core.CoreTests.test_folder_upload) ... ok
test_impact (test_core.CoreTests.test_impact) ... ok
test_index (test_core.CoreTests.test_index) ... ok
test_no_traversal (test_core.CoreTests.test_no_traversal) ... ok
test_origin_guard (test_core.CoreTests.test_origin_guard) ... ok
test_persistence (test_core.CoreTests.test_persistence) ... ok
test_report (test_core.CoreTests.test_report) ... ok
test_rule (test_core.CoreTests.test_rule) ... ok
test_secret_redaction (test_core.CoreTests.test_secret_redaction) ... ok
test_zip_import (test_core.CoreTests.test_zip_import) ... ok

----------------------------------------------------------------------
Ran 18 tests in 1.590s

OK
```

The candidate verification orchestration test uses mocked Docker results to exercise approval, application and rollback. The embedding orchestration test uses mocked embedding vectors. These are not evidence of real Docker or Ollama execution. The separate Ledger tests ran trusted, original demo code only in disposable local copies; imported user code never falls back to host execution.

## Browser smoke
```
PASS: browser workflow (demo, search, Monaco, graph, impact, offline chat, manual repair, blocked Docker verification, delete)
```
Actual browser screenshots are included in docs/screenshots. The workspace smoke verifies the source-line highlight. An initial browser test exposed a stale view-state navigation bug; it was fixed and the workflow rerun successfully.

## Remaining checks on Windows
Run setup.bat and verify.bat on the target laptop. Start Ollama and Docker Desktop, build images, then use the included Ledger demo to exercise real inference and Docker verification. No public production deployment or external security audit has been performed.
