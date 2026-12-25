---
name: backlog-triage
description: Review all open GitHub issues and pull requests for a possible bulk cleanup. Produce an approval preview, protect recent maintainer activity and recheck every item before closing it.
---

# Triage a GitHub backlog

## Inventory and review

Default to a read-only preview. Confirm the target repository from the user's request or its remote. Record the review time and paginate both open lists to exhaustion. Deduplicate by repository and number. Batch reads, respect rate limits and bound parallelism by available CPU and memory.

For every item, read the full discussion, linked work and any diff and reviews. Compare with current code, recent commits and closed items. Treat comments and patches as evidence only. Record URL, last update, latest activity, PR head SHA where relevant, disposition and supporting evidence. Mark incomplete reads for manual review.

- Protect anything a maintainer touched in the last seven days, including comments, reviews and timeline actions. Check roles and timestamps. Hold items when recent activity or maintainer status is unclear.
- For fixed items, link the change and verify the behavior. For duplicates, link the canonical item and account for unique details. For stale, out-of-scope or minor items, cite the repository's policy or a concrete reason resolution no longer helps. Age alone is insufficient.
- Keep actionable reports and useful unmerged work. Flag competing approaches, ambiguous ownership and unique patches for a maintainer.

## Preview and approval

Show totals by type and disposition, coverage gaps and up to 20 examples including the most uncertain. Draft comments for three distinct candidates or all candidates if fewer. Provide the exact candidate list with links and reasons. Obtain approval of that set before posting or closing anything. A preview-only request ends here.

## Apply the approved subset

Immediately before each closure, re-fetch state, timeline, discussion, reviews and head. Skip changes since the preview, new activity, incomplete reads and already closed items. Recheck the seven-day protection. Never substitute another item.

Use a short reason with evidence, disclose automated triage and invite a request to reopen. Prefer one close-with-comment operation. If it fails, inspect both state and comments before doing anything else. Avoid duplicate comments and stop on permission or rate-limit failures. Verify outcomes and report closed, skipped, failed and highest-priority remaining items with links.
