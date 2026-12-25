---
name: slop-audit
description: Perform a read-only, file-by-file audit for redundant source code and low-value tests. Verify removal candidates against hidden consumers and report deduplicated line counts and risk.
---

# Audit unnecessary code

Keep this pass read-only, including when a cleanup seems obvious.

1. Build a short catalog of concrete failure patterns from relevant public examples and local conventions. Search for examples without sending private code. Include tests that cannot fail, pass-through wrappers, redundant comments, expired compatibility paths, impossible branches and duplicated logic. Use `test-audit` for tests. A pattern match only creates a candidate.
2. Enumerate every source and test file in scope, including new local files. Track reviewed paths and exclusions. Read each file in full, in batches if needed. Record unreadable or unfinished paths and give a resume point for partial coverage. Never extrapolate from a sample.
3. Record each candidate's location, proposed removal, replacement if needed and the behavior at stake. Give a second reviewer the task of defending it when available. Otherwise do a separate counterargument pass. Trace dynamic loading, framework conventions, configuration, build scripts, public exports, downstream installs and compatibility promises. Retain anything with a concrete purpose. Flag unresolved consumers separately.
4. Union overlapping line ranges per file. Count each line once, keeping one canonical implementation for duplicates and subtracting necessary replacement lines from estimated net savings. Do not count uncertain removals in the safe total.

Report coverage first. Group findings by pattern with file and line evidence, the strongest reason to keep each, estimated net lines removable, risk (low, medium, high) and a verification step. Separate functional bugs from cleanup. Never infer who authored code from its style.
