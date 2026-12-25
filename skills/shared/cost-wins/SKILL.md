---
name: cost-wins
description: Find application infrastructure spend and user latency that can be reduced together. Use for cost audits involving database traffic, provider usage, payloads, logs, caches or background jobs.
---

# Reduce application cost and latency

Start with the requested service and billing period. Look for authorized read-only usage reports, invoices, pricing tiers and traces. Ask early for missing billing inputs while continuing with unit counts. Keep private records local and summarize only the needed aggregates.

1. Trace high-volume journeys from request to billable operations. Look for query fan-out, unused fields, repeated reads, oversized transfers, excess logging and scheduled jobs with no consumers. Record volume, calls or bytes per operation, latency distribution and how much lies on the user's critical path.
2. Estimate avoidable monthly units using observed volume. Apply marginal prices, allowances, minimum commitments and tier changes. Separate lower resource use from an actual reduction in the bill. Where prices or volumes are unknown, give the formula and missing inputs. Avoid counting the same saving in two changes.
3. Before building, have an independent reviewer challenge the estimate when available, or make a separate pass to disprove it. Check cache invalidation, tenant isolation, consistency, observability, failure paths and cost shifted to another provider. Drop disproved ideas.
4. For requested fixes, isolate one improvement at a time. Compare equivalent outputs, operation counts and latency under matching load, including cold or failed dependencies. Get specific approval before changing billing, authorization, migrations or data deletion.
5. Revisit remaining database round trips from a fresh perspective after each pass. End after two consecutive passes without a viable change or when the user's budget ends.

Rank surviving options by monthly savings, user impact, confidence and risk. Separate measured numbers from projections. If asked to publish, open one PR per win and link its measurements. Track CI and address reviews within the requested scope. Merge only with explicit authorization covering the change.
