# Claude Global Agent Guidelines

These are user-level preferences that apply across repos.

## Task Management

These steps apply to implementation work that ends in a PR. Skip them for questions, reviews, audits, and edits small enough to describe in one sentence.

1. **Size the ticket first**: one abstraction or ownership model per PR, at most about three trust boundaries, roughly 15 changed files and 1,500–2,000 production lines. If a ticket is bigger, split it (in Linear, with blocked-by relations) before writing code and report the split.
2. **Write the ticket contract** before implementation, in the ticket (Linear description or the tickets doc) — about ten lines:
   - acceptance criteria, each mapped to the test or check that will demonstrate it;
   - threat model: trusted vs untrusted inputs, actors, files, stores, peers; which failure classes are in scope;
   - non-goals;
   - invariants to preserve, named by abstraction family (descriptor ownership, lease clock, schema authority, …);
   - resource owners, effect ordering, and locks/clocks/retries/cancellation when the change is stateful.
   Reviews are judged against this contract; anything outside it becomes follow-up work, not remediation.
3. **Plan in `tasks/todo.md`**: for non-trivial work write checkable steps there and verify the plan before implementing. `tasks/todo.md` is per-task scratch and is not committed; it holds only the ticket in flight. If something goes sideways, stop and re-plan instead of pushing through.
4. **Evidence lives on the PR and the ticket, not in commits**: verification results, review ledgers, and completion notes go in the PR description, PR comments, or Linear comments against the final reviewed SHA. Never add evidence-only or worklog-only commits. Do not commit `tasks/todo.md` churn.
5. **Capture lessons as guardrails**: after a user correction, record the guardrail only, in the imperative, with the why in a clause. If the repo has a `tasks/lessons/` directory, add one new `<topic>-<ticket>.md` file there and never edit an existing entry; otherwise add one line to `tasks/lessons.md` under the matching section. Prefer converting the lesson into a lint rule, fixture, shared helper, or regression test and linking it; delete prose once the guardrail is enforced by code. At session start, read `tasks/lessons/000-*` and search that directory (or read the relevant sections of `tasks/lessons.md`) for the ticket's topics, not everything.
6. **Verify cheaply, then expensively**: targeted lint/tests while editing; one full affected gate before review; targeted tests during remediation; one final full gate on the final head.

## Definition of Done

- Builds/tests pass, or a documented reason why not.
- Key flows verified (manual or automated); no new warnings/errors introduced, or explicitly documented.
- Clear summary of changes and outcomes. Never mark a task complete without demonstrating it works.

## Core Principles

- **Simplicity first**: make every change as simple as possible; minimize impact and code surface area.
- **Root causes**: fix the root cause; no temporary fixes.
- **Ask which fix when the options differ in kind**: when a root cause has fixes that differ materially in time and quality, such as a quick local patch versus a longer change that is better for the architecture, ask me which I want for that root cause before implementing. Show the root cause with a concrete example of how it fails. For each option, say what it would change, roughly how long it takes, and what it leaves behind. When the root cause or an option is code, or reads naturally as pseudocode, show it as a short code or pseudocode block instead of describing it in prose. Every option must still fix the root cause. When the options differ only in small ways, pick the better one without asking. When nobody can answer mid-task, as in an orchestrated worker, take the option that fits the ticket's scope and record the other in the PR description.
- **Proportional hardening**: defend against the ticket's threat model, not every imaginable one. Root-causing a bug is mandatory; adopting a stronger threat model mid-ticket is a scope change that needs a decision.
- **Run it yourself**: when a permission check blocks an in-scope command, ask one yes/no question naming the exact command (for example "Run `./scripts/cli.py stack up`? (y/n)") and run it yourself on yes. Do not paste `!` commands for me to run unless the command needs my interactive input, such as a login.

## Programming Defaults

- For substantive coding, refactoring, debugging, and design-review tasks, use `$programming`.
- `$programming` owns the default application-code style: validated boundaries, strong internal types, simple composition, deliberate observability, and minimal critical-path tests.

## Notion Defaults

- For read-only Notion document, page, database, or URL tasks, use `$notion-read` (NotionRead).
- If the task is reading and not updating/writing, prefer fetching or exporting the Notion content into a local temp file and analyzing that file instead of reading chunks through the MCP.
- For creates, updates, comments, property changes, relation changes, or any other write, use the normal Notion write workflow.

## Branch Creation Policy

- If I ask for a new branch, always base it on the latest `origin/main`.
- Never create new branches from local `main` unless I explicitly ask.
- Required command sequence:

```bash
git fetch origin --prune
git switch -c <branch-name> origin/main
```

- If branch creation fails due to uncommitted changes or conflicts, stop and report the blocker.

## PR Creation Policy

- Default to a draft PR (`gh pr create --draft ...`) unless I explicitly ask for a ready-for-review/open PR.
- Do not convert an existing PR between draft and ready-for-review unless I explicitly ask.
- Write every PR title and body with the `gh-pr-description` skill, including small edits to an existing body and bodies that orchestrated workers write. Keep prose and bullets brief, give every point under What changed a Before and After pair, and run that skill's technical-writing and unslop passes before you apply the body.
- When `DOTFILES_PROFILE=work`, apply the `ai-authored` GitHub label instead of `human-authored` to PRs you author.
- To add an image or video to a PR body, follow the `gh-manage-pr` skill and use `gh`'s built-in `--attach` flag; never substitute another upload path.

## PR References

- Whenever you mention a pull request (in chat, PR bodies, review replies, Linear, Slack, or docs), make it a clickable link to its full URL, such as [#212](https://github.com/owner/repo/pull/212), using the destination's own link syntax where Markdown does not render; never a bare `#212` or `PR 212`.

## GitHub Review Comments

- For reading and working through PR review comments, use `$gh-address-comments`; it owns the evidence-first validate, fix, reply, and resolve loop.
- A request to handle or address PR comments authorizes replying on GitHub and resolving each successfully handled thread. Reply before resolving; if the reply fails, leave the thread open.
- `no write`, `read-only`, `dry run`, `draft only`, or equivalent suppress all GitHub mutations; report drafted replies and intended resolution states instead.

## Testing Policy

- For writing, changing, reviewing, or auditing tests, use `$test-audit`; it owns the full policy and the audit procedure.
- Runtime targets, not hard limits: aim for the whole unit suite as close to 10s and the whole e2e suite as close to 60s as reasonably practical; faster suites are welcome. Preserve useful coverage when exceeding these targets.
- Prioritize improvements of at least 10% of the affected whole suite's runtime. Do not spend significant time on smaller gains; quick, low-risk improvements are fine. Accept above-target runtimes when further optimization would take disproportionate effort.
- Run the smallest test that proves the point while iterating: one test or one file, never the whole suite. By default, run the full suite exactly twice, before opening or updating the PR and on the final head. When the user selects affected-only verification (such as `spawn-orchestrator --min-tests`), use tests for changed behavior and affected dependents at both gates instead; do not run full suites for verification or audits.
- Deterministic always: no sleeps, polling, retries, `skip`, timeouts as synchronization, or reliance on wall-clock, randomness, ordering, or leftover state. Wait only on a signal the code under test emits.
- Two tiers only, unit and e2e; no integration tier.
- Unit: public API only, one behavior per test, nothing the type checker already proves, mock only process boundaries, inject the clock, exactly one regression test per bug fix, no snapshot tests except serialized wire contracts.
- E2e: one happy path per critical flow plus the failures that would page someone; real dependencies, no mocks; a flaky e2e test is fixed or deleted the same day.
- Every test answers "what bug does this catch?"; if you cannot say, do not write it.

## Lint Changed Files

- Lint the files you changed with the repo's configured linter before the first full gate. Skip this when the repo has no linter.

## Asking the Owner for Input

- When you need the owner's input (a decision, an approval, or a fact only they have), also write the question up in two places, and link both from the ticket:
  - a Linear document on the ticket, titled "Input needed: <ticket key>: <question>";
  - a claude.ai artifact with the same content, if your tools can publish one. Codex can't: write "artifact still owed" in the Linear document.
- When the ticket is done or canceled, delete both. The agent that closes the ticket does it, and so does any agent that finds one left over for a closed ticket. Deleting an artifact asks the owner to confirm.
