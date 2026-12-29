# Proposed research contribution
Synthexis AI: A Dependency-Aware Multi-Agent Framework for Evidence-Based Automated Software Repair and Regression Verification.

Research question: Can a repository-grounded assistant with explicit dependency impact analysis and test-based patch ranking produce more reliably verified repairs than an unverified single-agent baseline?

Method: create original controlled repositories containing labeled bugs, expected dependency links and independent regression suites. Compare direct model suggestions against retrieval-grounded repair, then against verification and ranking. Record exact model versions, context size, hardware, seeds where possible, repository sizes, and tool versions. Evaluate detection precision/recall, accepted-patch pass rate on separate held-out tests, false acceptance, impact prediction precision/recall, changed lines, repair latency and resource use. Compare all candidates on the same immutable baseline. Use repeated trials and report uncertainty, selection bias, model nondeterminism and incomplete static analysis.

The included Ledger demo is a starting point for reproducible evaluation, not a scientifically validated dataset. No novelty, accuracy or performance claim is established by this release; perform literature review and comparative experiments before publication.
