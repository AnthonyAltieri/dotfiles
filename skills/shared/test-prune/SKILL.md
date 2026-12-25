---
name: test-prune
description: Use recent CI failures and local agent history to identify which tests caught real regressions and which can be trimmed or removed. Use for evidence-based suite reduction and timing comparisons.
---

# Prune tests using failure history

Use `test-audit` for test policy, tiers, determinism and verification gates. Respect affected-only verification. Start with the last 30 days unless the user specifies a different window.

1. Establish unit and e2e runtimes, CI wall time and the rate of spurious failures from comparable existing runs. Group reruns by revision and distinguish infrastructure, flaky tests, real regressions and unknown causes. Prefer historical repeats to running the suite repeatedly. State sample sizes and missing evidence.
2. Inspect failures in real changes and relevant local agent sessions. Match failing assertions to the bug and subsequent fix, accounting for renames. Protect tests that demonstrably caught defects and record the behavior each protects. Keep private session details out of published evidence.
3. Classify remaining tests as keep, trim or delete. For each, name the plausible bug it catches and whether another check catches the same bug. A passing streak alone tells you little about a test's value. Look for vacuous assertions, type-only checks, framework tests and obsolete expectations. Verify that removed behavior has no continuing compatibility contract.
4. For every cut, identify surviving coverage or show why the behavior no longer matters. When uncertain, introduce a small representative fault in a disposable copy and check which tests detect it. Keep unresolved cases. Never set a deletion quota.
5. Only edit when requested. Run focused checks during changes, then compare timings under the same conditions at the permitted gates. If CI did not improve, trace the longest dependency chain and report the limiting job. Keep unrelated pipeline work separate.

Deliver counts, file and test names, reasons, protected regressions, timing deltas and outstanding risks. If publication is requested, group the scoped cleanup in one PR with before and after evidence.
