---
name: 10x-hunt
description: Hunt for order-of-magnitude application runtime improvements across a codebase. Use for exploratory performance work spanning multiple paths, with reproducible baselines and ranked fixes.
---

# Hunt for a 10× runtime improvement

Treat 10× as a hypothesis. Start with the user's workloads or identify the most important user journeys. Define the metric users experience, the input scale and a correctness check for each.

1. Map startup, rendering, network, database, memory pressure and background work to these journeys. Split independent investigations when parallel work is available. Use `perf-trace` for individual slow paths. Run competing benchmarks separately to avoid contention.
2. Measure the baseline before suggesting fixes. Record revision, command, dataset, hardware, cache state, sample size and spread. Look for unnecessary repeated work and changes in scaling. Quantify the ceiling first. Removing a step that takes 20% of serial elapsed time can improve the whole journey by at most 1.25×.
3. For each credible candidate, identify a way to disprove it. When implementation is requested, give independent fixes separate worktrees, verify equivalent results and remeasure under the original conditions. Exercise relevant extremes such as a large account, constrained device, slow network or interrupted request. Check for work shifted to another phase.
4. Keep a ranked table of baseline, new value, local and end-to-end speedup, reach, risk (low, medium, high) and remaining uncertainty. Reduce risk by narrowing the change and checking regressions. When publishing is requested, give each win its own linked PR headed `10WH (10x Win Hunt)` in the description.

If a long hunt is requested, revisit progress at one to two hour intervals within the authorized budget. Redirect stalled investigations to unmeasured paths. Stop when the scope or budget is exhausted. Report smaller verified gains and ruled-out paths even when nothing reaches 10×.
