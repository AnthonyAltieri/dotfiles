---
name: agent-retention
description: Audit or configure coding agent conversation history retention across machines and profiles. Use for keeping at least six months of sessions or diagnosing premature history cleanup.
---

# Keep agent history

Target at least six calendar months unless the user specifies another horizon. For settings measured in days, use at least 184 days for six months. Preserve longer or unlimited retention.

1. Inventory agents and profiles from the requested machines, dotfiles and installed clients. Distinguish a declared profile from a machine you verified. List inaccessible hosts separately. Start with the current machine when no fleet is specified.
2. For each installed version, check built-in help or its official docs for transcript storage, cleanup defaults, units, overrides and size limits. Distinguish resumable session files from shell history, prompt indexes and provider-side retention. Check for independent cleanup jobs. A byte cap alone cannot promise a minimum age.
3. Report host, agent, effective setting, controlling file, limiting factor and proposed change. Inspect metadata only. Flag disabled history, managed restrictions and the privacy implications of retaining additional content before enabling collection.
4. For requested changes, edit the owning configuration, preserving unrelated settings. Respect existing privacy choices and organization policies. Never copy transcripts between machines or run cleanup to test expiry.
5. Validate the config, inspect the effective value after any authorized activation and report pending reloads or unreachable machines. Give the prior value for rollback. An observed oldest file only establishes what survived so far.
