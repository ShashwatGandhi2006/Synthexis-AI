# Security model

Synthexis is intended for a single trusted local desktop user. The service defaults to 127.0.0.1; host and origin checks reduce cross-site requests. There is no remote authentication boundary. Never expose it to other users or the Internet.

- ZIP paths are validated against traversal, absolute paths, Windows reserved names and duplicate paths; symlinks are rejected. Managed file access is confined to its project. Some large/generated/secret files are skipped. Importing does not intentionally execute project code.
- Common credentials are heuristically redacted in indexed snippets, findings, logs and AI context, and conventional secret files are omitted. Redaction is incomplete by nature. Raw imported files remain in the managed copy and Git history. Do not import secrets; inspect export content before sharing.
- Python AST and isolated Ruff are used for deterministic checks. Security findings are candidates for human review, not proof of exploitation or completeness.
- Execution uses fixed test commands in dedicated Linux Docker containers, no network, non-root user, no privileges, no capabilities, process/CPU/memory limits, readonly root/project mount, temporary /tmp, time/output bounds, and cleanup. No fallback host execution occurs. Container isolation is not perfect; use a dedicated machine/VM for hostile repositories. Test output can lie, and a passing suite cannot prove correctness.
- User approval is required to apply verified source candidates and restore snapshots. Imported repository tests remain constant in the repair workflow; source can still affect the behavior of tests. Do not treat test success as proof.
- GitHub import downloads only public archives for a constrained URL; no remote pushes or credential storage. No private GitHub auth in this release.
- Repository text is untrusted context; prompts instruct local models not to obey embedded instructions. No model tool invocation grants shell access. AI output is never automatically applied.
