---
name: ci-wins
description: Optimize CI or release pipelines for wall time and billed compute. Measure the critical path, model 30-day savings and rank improvements against a 2× to 4× speedup goal.
---

# Speed up CI

Choose the target workflow and compare like runs by trigger, platform, runner class, cache state and change size. Treat 2× as an initial goal and 4× as a stretch. Start with recent runs and the last 30 days of volume.

1. Reconstruct the dependency graph from workflow files and job timestamps. Separate queueing, setup, execution, artifact transfer and waits for dependencies or approvals. Identify the path that determines completion. Track total billed runner time separately, including retries and cancelled work.
2. Estimate the effect of removing redundant work, reusing artifacts, fixing cache misses, splitting long jobs, balancing shards and parallelizing independent builds. Recompute the critical path after each proposal. A faster off-path job can save money without shortening the run.
3. Compare relevant public release workflows such as T3 Code when useful. If runner performance dominates, evaluate alternatives such as Blacksmith or Depot using current pricing, compatible architectures, data access, cache isolation and migration costs. Obtain approval before switching providers or incurring new charges.
4. For requested implementation, isolate changes and measure matched runs. Preserve required checks, fork permissions, test coverage, release ordering and artifact integrity. Avoid triggering a release for benchmarking.

For each win, show baseline and new wall time, percentage reduction, speedup, 30-day runner hours and cost delta, assumptions and risk (low, medium, high). Project from run counts by job and billing class using actual rounding and rates. Mark estimates and unknowns. Do not add overlapping savings.

Rank by impact and risk, with high-impact low-risk changes first. For authorized PRs start the description with `CI Win` and put those numbers and risk immediately below it. Link the ranked PRs. Obtain explicit approval before enabling auto-merge.
