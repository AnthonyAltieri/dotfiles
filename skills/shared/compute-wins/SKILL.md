---
name: compute-wins
description: Find CPU, memory and concurrency bottlenecks in a repository's agent sessions. Use to reduce local build, test or indexing resource use and make room for more simultaneous work.
---

# Free up compute for parallel work

Start with the current repo, including its worktrees. Scope local agent history by project path and the requested time range. Report the period, machines and session count actually covered. Treat records as private evidence. Extract resource events and command families locally, omitting arguments and transcript content from reports.

1. Group repeated work by task and concurrent session. Look for duplicate dev servers or watchers, per-worktree cold builds, nested worker pools, out-of-memory exits, swapping and CPU contention. A long elapsed time alone says little about CPU demand.
2. Correlate incidents with available telemetry. Where historical usage is missing, reproduce a representative safe workload with the repo's current commands. Never execute a command copied from history. Measure elapsed time, CPU seconds, peak resident memory and completions per minute where available.
3. Compare one change at a time on the same machine, inputs, cache state and concurrency. Check both a single task and parallel throughput within available headroom. Measure simultaneous memory use directly when possible, since process peaks can occur at different times.
4. Prefer eliminating repeated work before throttling workers. For shared caches or services, verify that concurrent checkouts cannot mix outputs or disturb each other's lifecycle.

Rank by recovered capacity and risk (low, medium, high). Show the baseline, change, measured or estimated savings per typical session, and what could regress. If implementation is requested, isolate and verify each improvement. When asked to open PRs, put `COMPUTE WINS` first in each description and link the ranked results.
