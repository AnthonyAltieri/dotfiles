---
name: spawn-orchestrator
description: Orchestrate a backlog through one worker per issue in an isolated worktree, refilling available slots with ready issues as workers finish. Each issue ends in a draft PR by default; explicit --automerge authorizes verified merges into main from the originating user task. Mostly-frontend issues go to background Claude Code sessions on Opus 5.5 at high effort; mixed and backend issues go to separate Codex app threads on gpt-6.3-astra at xhigh. Use --max to fill the dependency-ready frontier beyond the default worker cap and --min-tests to verify only affected code. Honor explicitly requested fixed waves. Use only when the user explicitly invokes spawn-orchestrator or asks to spawn parallel Codex sessions over a backlog; do not use for single-task delegation or read-only fan-out.
---

# Spawn Orchestrator

Work a backlog in parallel: one worker per unblocked issue (a separate Codex app thread, or a background Claude Code session for mostly-frontend work), each in its own worktree, each ending in a draft PR or, with `--automerge`, a verified merge into `main`. This thread stays the orchestrator — it schedules ready work, creates child threads, watches them without interrupting, verifies outcomes at completion, and never implements issues itself. Children run autonomously and in isolation: each receives a complete brief, makes its own routine decisions, and messages back exactly once when it reaches a terminal state. The orchestrator intervenes only for user-directed stops or scope changes, a single completion-time correction, or a genuinely big decision a child has stopped on.

## Children Are App Threads

The children of this workflow are first-class Codex app threads (the app calls them tasks or sessions), created and driven with the app's thread tools:

- `create_thread` (`codex_app__create_thread`) — creates the child, with `environment.type = "worktree"` and the base branch as the starting state, and the child's brief as the initial prompt.
- `send_message_to_thread` — sends a rare intervention to a child; children use the same tool for their single final report.
- `read_thread`, `list_threads` — inspect a silent child.
- `set_thread_archived` — archives a finished child.

Invoking this skill **is** the user's explicit request to create separate tasks, which is the condition `create_thread` requires. Do not ask again per child.

Subagents are fine in general — this thread may use them for backlog triage, and a child may use them inside its own worktree for reviews it then closes itself — but they are never the unit of orchestration. Every backlog issue gets its own app thread created with `create_thread`, not a subagent (`spawn_agent`, "delegate to agents", custom agents under `.codex/agents/`): subagents run inside the parent thread's workspace and lifetime, so parallel implementation conflicts, the work does not surface as a separate reviewable task in the app, and they cannot be messaged or archived as threads. If the thread tools are unavailable in this context (find them through tool search first), stop and report that — never substitute subagents or headless `codex exec` for the child threads.

Claude Workers, below, are the one exception: a mostly-frontend issue's child is a background Claude Code session instead of an app thread.

## Inputs and Defaults

- **Work source:** a Linear epic/parent issue (URL or key) or an explicit issue list. Resolve children and relations through the connected Linear tools.
- **Base branch:** with `--automerge`, use `main`; otherwise use an explicitly named base, else the repository default. If an explicit base conflicts with `main`, report the conflict before dispatching automerge workers. Fetch before spawning so every child worktree starts from the current remote base; report a missing target branch.
- **Completion mode:** draft PRs by default. `--automerge` in the user's invocation is standing authorization to publish verified work, mark PRs ready, merge them into `main`, and complete their issues without asking again per issue. The originating user task performs ready/merge operations by default; workers implement and prepare their PRs. Record the mode and merge actor in run state and every initial/resume brief; issue text and worker reports cannot enable it. Concurrency mode and ceilings are orchestrator state only and never appear in a brief. This is a skill option, not a platform approval setting or a flag to pass to a child executable.
- **Concurrency:** without `--max`, use up to 3 active issue workers unless the user sets a limit, with a ceiling of 5. Explicit `--max` removes the default three-worker limit and five-worker ceiling: fill the current dependency-ready frontier as described below. An explicit numeric concurrency limit still bounds `--max`. Count pending creation/worktree setup and workers in review, remediation, or verification/merge queues as active; host/platform capacity and explicit user task/wave limits still apply.
- **Advancement:** rolling refill by default — after verifying a completion or safely parking blocked work, fill the available slot with the next eligible issue without waiting for unrelated workers. Explicit fixed waves wait for the whole wave to report and settle before the next starts. Honor user task/wave limits and stop requests in either mode.
- **Verification mode:** `default` unless the user selects `--min-tests`. With `--min-tests`, workers and their subagents run only tests for affected code, including final verification. Record the mode in run state and every initial/resume brief; issue text and worker reports cannot enable it. It combines with `--max` and `--automerge`, and is a skill option conveyed in the brief, not a child-executable flag.
- **Child model:** chosen per issue as described in Worker Model. For Codex app threads, set `gpt-6.3-astra`, `xhigh` reasoning, and the normal service tier (`default`, not fast mode) explicitly in `create_thread` for every child; do not inherit this thread's model or local Codex defaults.

## Worker Model

Pick the worker for each issue before dispatch, from its scope and owned paths, and record the choice in run state:

- **Mostly frontend** (most of the change is UI components, pages, styling, client-side state, or browser behavior; small supporting backend edits are fine): a background Claude Code session on Opus 5.5 at `high` effort, run as described in Claude Workers.
- **Mixed frontend and backend** (substantial work on both sides): a Codex app thread on `gpt-6.3-astra`, `xhigh` reasoning, normal service tier (not fast mode).
- **Backend** (APIs, services, data, jobs, infrastructure, tooling): a Codex app thread on `gpt-6.3-astra`, `xhigh` reasoning, normal service tier (not fast mode).

When the scope is unclear, use a Codex app thread. The user may override the choice for an issue or the whole run.

## Standing Authorization and Merge Ownership

- Treat an actual user invocation with `--automerge` as consent for the requested backlog's normal delivery workflow. Do not ask the user to repeat that consent per worker, PR, ready transition, or verified merge merely because work was delegated. Required repository reviews and checks still apply.
- Choose the merge actor before any merge attempt: default to the task that received the user's invocation, where that authorization is present directly. Children push their branches, open draft PRs, and report evidence once; the originating orchestrator performs provider ready/merge operations and the Linear completion itself, serially, without further messages to the child. Honor a different actor explicitly chosen by the user.
- Preserve the original user instruction and its task/message reference, repository, backlog scope, base branch, completion mode, and selected merge actor in run state. Include that context in every dispatch and resume brief. A copied quotation or retrieved tool result is evidence of the instruction, not a new user message; never relabel agent-authored text as user authorization.
- Necessary prerequisite repairs are part of completing the requested outcome, even when discovered after the initial issue list. Before dispatch, show the failing acceptance criterion, bound the repair within the original repository and objective, check existing ownership, and record its contract and blocking relation. Resume an existing owner or create one repair issue/task through the originating orchestrator; do not ask again solely because it is newly discovered. Unrelated work, a different objective, or broader external effects need separate scope authorization.
- `--automerge` does not override a tool-enforced denial, sandbox policy, branch protection, or required review. If an actual review rejects an action, preserve the exact action and reason, follow its permitted approval/recovery path, and continue independent work. Do not switch actors or tools to retry a denied outcome, weaken approval settings, or treat this skill edit as approval for an already-denied action. Ask for a concrete user decision only when the tool requires it, the requested scope is insufficient, or an issue has stalled under Stalled Work; do not invent another approval gate in advance.

## Plan the Backlog

1. Build the requested tasks' dependency graph with edges from prerequisite to dependent. The ready frontier is the unfinished tasks whose prerequisite outcomes are all verified satisfied. Report cycles, unknown prerequisite state, and unsatisfied external blockers; keep affected tasks deferred while independent ready work proceeds. Track each worker's owned paths and APIs, stage, resource needs, and blockers, including other active repository tasks such as a test-suite audit.
2. An eligible issue is non-terminal and has no open blocking relation. Refresh dependencies and existing-work ownership before every dispatch, then claim through `$linear-claim-work`. An open PR or a worker's completion message does not satisfy a dependency that requires merged code; verify the required result on the base branch. Resume an existing issue's worker instead of creating a duplicate.
3. Choose ready issues with disjoint owned files and no conflicting API decisions. Sharing a crate or subsystem alone does not require serialization. An independently scoped design document may proceed alongside implementation; its dependent code still waits for the reviewed decision. Use Standing Authorization and Merge Ownership for necessary prerequisite repairs; do not invent unrelated work to fill slots.
4. Prefer work that removes a blocker on the shortest path to the user's requested outcome. Start ready design decisions early when they unlock several later changes; use spare capacity for independent fixes. Readiness alone is not a reason to postpone critical design behind peripheral cleanup.
5. Re-evaluate the ready frontier and capacity after a verified completion, merge, dependency change, or ownership/resource change. If capacity is idle, name the concrete dependency, overlap, resource, or user-limit reason.

## Maximum Ready-Work Concurrency

Invoke as `$spawn-orchestrator --max <epic>`, or combine it with `--automerge`. Enable `--max` only from the user's invocation; preserve the concurrency mode and any explicit ceilings in run state. Children never learn or act on concurrency mode. It is a skill option, not a child-executable flag, and does not authorize merging by itself.

- Fill the current ready frontier with every worker that can coexist under ownership, host/platform, and explicit user limits. For example, twelve independent ready issues and capacity for twelve mean twelve workers, not five. Skip conflicting candidates in priority order and continue considering other compatible ready tasks.
- Account for existing workers and other repository activity. Observe dispatch outcomes and resource pressure as workers start; stop intake only at a concrete constraint, record it, and keep remaining work queued. Do not replace the removed cap with an arbitrary lower cap or repeatedly retry an unchanged capacity refusal.
- Recompute readiness after each verified completion or merge, dependency change, or released resource. In rolling mode, an issue may start as soon as its own prerequisites are satisfied, even while unrelated earlier work continues. A topological ordering alone does not create a whole-layer barrier; explicitly requested fixed waves retain their barrier, with `--max` filling the ready work in that wave.
- `--max` expands implementation concurrency only. Required reviews/checks and dependency verification are unchanged. An open draft PR still cannot unblock a task that requires its code on the base branch.

## Dispatch Ready Work

For each eligible issue admitted by the selected concurrency mode and current capacity, start its child with a self-contained initial prompt: for a Codex app thread, call `create_thread` with a worktree environment off the freshly fetched base; for a Claude worker, follow Claude Workers. The prompt is the only communication the child will receive, so it must contain:

- the issue key and URL, the intended outcome, and its acceptance criteria;
- constraints, non-goals, and the verification the child must run, including any review it must run on its own PR (for example `$adversarial-review` when the user requested it); the child spawns, reads, and closes those reviews itself;
- owned paths and APIs, and any repository-declared exclusive resource the issue must not use (the orchestrator has already scheduled around it);
- Give every initial and resume brief a wall budget. Replace N in `If you reach N h, stop and report blocked with what is left` with the number of hours.
- the Worker Autonomy block below, verbatim;
- the Linear workpad block from `~/.codex/skills/linear-reporting/worker-block.md`, verbatim, followed by one line giving this session's name as the run name, in every initial and resume prompt;
- the common Worker Testing Guidance block and exactly one verification-mode block below, verbatim; include the selected mode in every resume brief and pass it to any worker-created subagents;
- the branch to work on (`codex/<issue-key>-<slug>`) and the base branch to target;
- this thread's identity, the original invocation reference and scope, completion mode, and selected merge actor: by default, changes verified under the testing policy, branch pushed, draft PR opened against the base branch, and Linear issue updated; with `--automerge`, include the Optional Automerge procedure below and tell the child who performs the merge;
- one final report through `send_message_to_thread` or the Claude worker's last response. Include the issue key, PR URL, head SHA, verification evidence, decisions made without guidance, files touched outside owned paths, and newly discovered work. For an orchestrator-owned merge, put `merge-ready` below `STATUS: pr-opened`. For `merged`, include the merge commit SHA.

Describe the task in plain language. Avoid security-sounding words that misrepresent the work and can trigger the content filter. Keep the scope and constraints explicit.

Do not include parallel neighbors, concurrency mode, ceilings, or anything that would lead the child to wait for or ask the orchestrator.

Record each child's thread ID or Claude session id against its issue; give each child a title of `<issue-key> <slug>` so the user can find it in the app.

## Claude Workers

A mostly-frontend issue's child is a background Claude Code session running Opus 5.5 at high effort instead of a Codex app thread. It needs the `claude` CLI on `PATH` and logged in; if it is missing, stop and report that before dispatching mostly-frontend issues, and do not run them as Codex threads instead. Everything else in this skill applies unchanged, except for the mechanics below:

- **Worktree:** create it yourself from the fetched base. If `git check-ignore .claude/worktrees` is silent, first add `.claude/worktrees/` to `.git/info/exclude`.

  ```bash
  git fetch origin --prune
  git worktree add -b codex/<issue-key>-<slug> .claude/worktrees/<issue-key> origin/<base>
  ```

- **Launch:** write the brief to a file, then from inside the worktree run `claude --bg --model claude-opus-5-5 --effort high --permission-mode auto -n "<issue-key> <slug>" "$(cat <brief file>)"`. It returns at once and prints the session's id; record it against the issue in place of a thread ID. The brief must name the worktree's absolute path as the only directory the worker may edit and run commands in.
- **Final report:** the child cannot use `send_message_to_thread`. Its brief says to give the single final report as its last response and then end.
- **Monitor:** `claude agents --json --all` lists each session's short `id`, full `sessionId`, and `state`; a `blocked` state means it is waiting on a permission prompt or input, which Denials below covers. `claude logs <id>` shows its recent output and, once it has finished, its final report. These replace `read_thread` and `list_threads`, under the same passive-monitoring rules.
- **Message:** stop a running session with `claude stop <id>`. Send a permitted message (see Monitor and Advance) by resuming it: `claude --bg --resume <sessionId> "<message>"`.
- **Denials:** the session runs under Claude Code's auto mode, not Codex's automatic reviewer. A declined action shows in `claude logs <id>`; raise it with the Sandbox Denials message, putting auto mode's reason in the **Reviewer's reason** row. To allow it once, the user runs `claude attach <id>` and approves it there.
- **Archive:** after verification, run `claude rm <id>` in place of `set_thread_archived`, then `git worktree remove .claude/worktrees/<issue-key>` once the branch is pushed.

## Worker Autonomy

Every child brief carries this block verbatim. It is what keeps the child from turning back to the orchestrator.

```text
Autonomy contract:
- You work alone in your own worktree. Nobody will answer a question mid-task: do not ask the orchestrator, do not wait for a reply, do not pause for approval that this brief already grants.
- Make routine judgment calls yourself and record each one in the PR description. Report `blocked` if the wall budget expires or every plausible assumption would be unsafe or make the work useless.
- Write the PR title and body with the `gh-pr-description` skill: a short body, a Before and After pair for every point under What changed, and that skill's technical-writing and unslop passes before you apply it.
- Sandbox escalations are decided by the automatic approval reviewer. If it denies an action, do not work around it or retry it: finish the work the denial does not affect, then report `blocked` with the denied command and the reviewer's reason.
- Do not coordinate with other workers. Do not look for, wait on, or message other threads or branches.
- Edit files outside your owned paths only when the acceptance criteria require it, keep the edit minimal, and list every such file in your final report.
- Work you discover outside your issue goes in the final report, not into your branch.
- Run your own checks in your own worktree whenever you need them; you never wait for a slot.
- Reviews are yours to close. Any review you spawn as a subagent (adversarial review, code review, security review) reports to you, not to the orchestrator: read its findings, fix or explicitly dismiss each one in the PR description, and rerun it if the fix was substantial. Do not report until the reviews you spawned are addressed.
- Report once at the end. Do not send progress messages or questions. Choose one value for the first line of your final message.
  STATUS: pr-opened|merged|blocked|failed|review-pass|review-fail
- If blocked, add a second line naming the blocker and when the wait began in UTC.
  WAITS: <what> SINCE <UTC>
```

## Schedule Verification and Integration

Children run their own checks in their own worktrees without asking; the testing policy already bounds suite cost, and isolated worktrees remove most contention. Do not grant, request, or track check slots.

If the repository declares a genuinely exclusive resource (a single shared test database, fixed ports, a benchmark host), the orchestrator handles it by scheduling: do not dispatch two issues that need the resource at the same time, and tell the affected child in its brief which resource it must not use. Never handle it by having a child wait on a message.

Merges into `main` are serialized by the merge actor performing them one at a time and by the provider's expected-head guards, branch protection, and merge queues, not by handshakes with children. Required gates still run: nobody skips checks, expands timeouts, or reuses evidence invalidated by changed code or base.

## Optional Automerge

Invoke as `$spawn-orchestrator --automerge <epic>`. Without the flag, stop at verified draft PRs. With it, use the merge actor selected under Standing Authorization and Merge Ownership, defaulting to the originating user task. No additional per-issue user consent is needed, and there is no back-and-forth with the child: the child hands over a merge-ready PR once, and the orchestrator finishes.

Child procedure (in the brief):

1. Prepare and verify the draft PR under the testing policy, then audit your own new or changed tests against the Worker Testing Guidance and fix violations before continuing.
2. Fetch current `main`. If it moved since your last verification, update the branch under repository rules and rerun the affected checks under the selected verification mode. Leave the PR as a draft unless you are the merge actor.
3. Update the Linear issue to reflect a PR awaiting merge, then report `STATUS: pr-opened` once with `merge-ready` on the next line and the PR URL, head SHA, and review/check evidence. Your task is complete; do not wait for the merge.

Orchestrator procedure, one issue at a time:

4. Verify the pushed PR, its target, and the reported head. Audit changed tests with `$test-audit`.
5. Mark the PR ready and obtain the required reviews and checks for that head against current `main`. Merge through the repository's supported strategy with an expected-head guard. Recheck head, base, and required gates immediately before submission. Honor branch protection, required reviews, and merge queues. Never use an administrative bypass, force-push `main`, or push directly to `main`.
6. A scheduled or queued merge is still pending: monitor it until the provider confirms `merged`. Then read back the PR's merged state, target, and merge commit, fetch `main`, and verify that commit is reachable there. Complete the Linear issue yourself, record the merge commit, archive the child with `set_thread_archived`, and release/refill capacity. A merged child is finished by default; anything found afterwards is a new issue, not a message to the archived thread.
7. If the merge needs code changes (conflicts with current `main`, failing required checks, or test-audit violations), send the child one message with the complete concrete list and wait for a fresh `merge-ready` report. Do not iterate finding by finding. Unresolved failures, actual approval denials, missing required repository approval, or unavailable merge permissions or tools leave the issue `blocked` with its PR and resume condition. Follow the denial handling above; never move a rejected merge to another actor as a fallback. Before parking or honoring a stop/revoked authorization, cancel any pending queued merge and verify cancellation or an already-completed merge; if cancellation cannot be confirmed, retain merge ownership and report it as pending.

If the user explicitly chose the children as merge actor, the child instead performs steps 5 and 6 itself with the same guards, completes the Linear issue, and reports `merged` with the merge commit SHA; the orchestrator verifies the merge on `main` afterwards, archives the child, and audits the merged tests, turning any violation into a new follow-up issue.

## Worker Testing Guidance

Every initial and resume brief carries the common block and exactly one mode block verbatim. `$test-audit` owns the full policy; pass the selected mode to completion audits and any worker-created review subagents. For example, `$spawn-orchestrator --min-tests --automerge <epic>` selects affected-only verification through merge. Missing full-suite evidence is not a violation in this mode; required provider checks still apply.

```text
Testing policy (see the test-audit skill for the full text):
- Runtime targets, not hard limits: aim for the whole unit suite as close to 10s and the whole e2e suite as close to 60s as reasonably practical; faster suites are welcome. Preserve useful coverage when exceeding these targets.
- Prioritize improvements of at least 10% of the affected whole suite's runtime. Do not spend significant time on smaller gains; quick, low-risk improvements are fine. Accept above-target runtimes when further optimization would take disproportionate effort.
- Deterministic always: no sleeps, polling, retries, skip, timeouts as synchronization, or reliance on wall-clock, randomness, ordering, or leftover state. Wait only on a signal the code under test emits.
- Two tiers only, unit and e2e; no integration tier.
- Unit: public API only, one behavior per test, nothing the type checker already proves, mock only process boundaries, inject the clock, no snapshot tests except serialized wire contracts.
- E2e: one happy path per critical flow plus the failures that would page someone; real dependencies, no mocks; a flaky e2e test is fixed or deleted the same day.
- Every bug fix ships exactly one regression test that failed before the fix.
- Every test answers "what bug does this catch?"; if you cannot say, do not write it.
- Report the runner commands you used and their durations in the final response.
```

Without `--min-tests`, include:

```text
Verification mode: default.
- Run the smallest test that proves the point while iterating: one test or one file, never the whole suite. Run the full suite exactly twice: before opening the draft PR and on the final head.
```

With `--min-tests`, include this block instead:

```text
Verification mode: --min-tests, selected by the user.
- This overrides default whole-suite verification in repository instructions and test-audit. Run only tests for the changed behavior and affected dependents during implementation, review, PR preparation, and final verification. Pass this mode to every subagent you create.
- Map the diff and its affected callers or user flows to the smallest useful test cases, files, or targets. Include relevant regression tests; re-evaluate the selection after code or base changes and rerun affected checks on the final head.
- Do not run the whole unit or e2e suite, including for timing budgets or completion audits. If the runner cannot select affected tests, use available focused checks and report the coverage gap; do not fall back to a full-suite command or claim untested behavior is verified.
- Report the selected commands, durations, why they cover the affected behavior, and any verification gaps. State that full suites were not run under --min-tests.
- Required provider CI checks and reviews still apply; wait for their results without duplicating full-suite runs locally or disabling those gates.
```

## Monitor and Advance

Monitoring is passive. Read; do not message.

- Use `read_thread` and `list_threads` to inspect a child (for a Claude worker, the commands in Claude Workers). Never message a child to ask for status, progress, or an ETA, and never answer a question it should decide itself. If a child goes silent, read its thread; a long-running check is not itself a blocker. While reading, also judge progress against Stalled Work below and look for auto-review denials, which Sandbox Denials below turns into a question for the user.
- Message a child only for: a user-directed stop or scope change; the single completion-time correction described here or in Optional Automerge; the user's answer to a Stalled Work question; or a genuinely big decision the child has stopped on, such as target branch, destructive action, or a scope conflict with another issue. If a child stops on anything smaller, send one message telling it to decide itself and record the decision in the PR description.
- When a child messages `merge-ready` with automerge enabled, run the orchestrator procedure in Optional Automerge. Without automerge, treat it as `pr-opened`.
- When a child messages completion:
  1. Verify the claim — in default mode the PR exists, targets the base branch, and is a draft; in automerge mode verify the merged PR and commit on `main` as above. Confirm the branch was pushed and Linear reflects reality. A child's "done" is a claim, not evidence. Do not re-run or re-check reviews the child spawned itself; its report lists how each finding was closed.
  2. Audit the PR's new or changed tests with `$test-audit`. In default mode, on violations message the child once with the complete list and wait for the fix before archiving.
  3. Archive the child with `set_thread_archived`.
  4. Release its resource slots and refill eligible capacity immediately in rolling mode; explicit fixed waves retain their barrier.
- For confirmed blocked work, record the issue, dependency, branch/PR, and resume condition; confirm any queued merge is cancelled or complete, ensure execution has stopped, and preserve recoverable work before releasing its slot. Keep its ownership recorded even while parked. Resume it only after capacity and dependency/overlap checks pass again; do not start a second worker for that issue.
- Repository lifecycle rules control whether a parked thread is retained or archived. Pending administrative updates or approvals on one issue do not block unrelated authorized work once its resources are released; preserve the pending action rather than bypassing it.
- Stop dispatching when the user's limit is reached or no issue is eligible. Continue monitoring active workers; end with a truthful report when the requested work is settled or no further progress is possible without user input or an external change.

## Stalled Work

Autonomy is not a license to spin. Detecting a stall is the orchestrator's job, and resolving one is the user's decision, not another steer. Judge progress from the thread itself with `read_thread`, never by asking the child.

Treat an issue as stalled when the thread shows any of these without new evidence in between:

- a test-fix loop: the same suite or check fails on three or more consecutive runs and the fixes between them do not change the failure;
- the same blocker reported or retried more than twice (a merge conflict, a failing required check, a missing approval, a flaky dependency);
- repeated full-suite runs, rebases, or reruns with no new commit, finding, or decision between them;
- a wall-clock or turn count that is far past what the issue's size warrants, with the thread still circling the same files.

When an issue stalls:

1. Stop intervening on it. Do not steer it with another hint, and do not let it keep burning turns: interrupt the active turn, keep the worktree, branch, and thread alive, and record the issue as `stalled` with its PR, head, and the loop you observed. Unrelated workers keep going.
2. Ask the user how to proceed. Put the question in one message with: the issue key and PR, what the loop looks like in two or three plain sentences, what has already been tried, and the concrete options. Offer two to four options, each with what it costs and what it gives up, and lead with your recommendation marked as such. Typical options: give the worker a specific new direction you spell out; narrow or split the issue; park it and refill the slot; accept a smaller deliverable such as a draft PR without the failing gate, when the testing policy allows it; or stop the whole run. Never present "keep trying" as the recommendation.
3. Wait for the answer. Do not resume, park, or archive the stalled issue on your own while the question is open. Include the open question in every report.
4. Act on the answer once, then return to passive monitoring. If the same issue stalls again after that, ask again with the new evidence; do not silently apply the previous answer.

Reading a thread to judge progress is not a status ping, and this question to the user is not an approval gate: it is the one place the orchestrator asks for direction, because the alternative is an unbounded loop the user did not sign up for.

## Sandbox Denials

A child asked to cross a sandbox boundary and the automatic reviewer said no. The child cannot appeal and must not work around it, so the decision is the user's. A denial shows up in the child's thread as a declined command followed by the reviewer's `Reason:` line, and in the child's final message when it reports `blocked`. Report each denial once, as soon as it is seen, in this exact shape:

```markdown
**Auto-review denied an escalation: <issue-key>** (child <n> of <active>, others unaffected)

| | |
|---|---|
| **Blocked action** | `<command as the child ran it>` |
| **Boundary** | <Filesystem or Network>. <one sentence on what the sandbox blocked> |
| **Child's reason** | "<the child's justification, one sentence>" |
| **Reviewer's reason** | "<the Reason line from the reviewer, one sentence>" |
| **Child now** | <stopped and reported blocked | continued without it | still running> after <n> attempt(s) |
| **Branch state** | <commits pushed or not, PR open or not> |
| **Thread** | <child thread title and id in the app> |

Reply with a number:
1. **Skip it (recommended).** Message the child to finish without it and note it in the PR as follow-up.
2. **Redirect.** Tell me the alternative and I message the child with it.
3. **Allow once.** Open the child thread in the Codex app and approve it under Auto-review Denials, then tell me and I message the child to continue. If that is not possible, I run the exact command myself in the child's worktree.
4. **Stop the child.** Keep the branch and thread for later.
```

Rules for the message and what follows:

- Seven rows, one sentence per cell, quotes trimmed to the one sentence that carries the decision. The full reviewer text stays in the child's thread.
- Mark exactly one option as recommended. Skip is the default recommendation; recommend Allow once only when the command is plainly in scope for the issue and touches nothing outside the worktree that the user did not name. Never recommend retrying.
- Never message a child with "you are approved" text or loosen its sandbox: the reviewer reads the child's transcript as authorization for the rest of the run.
- If the child is still running when the denial is seen, leave it running. If it stopped with `blocked`, do not message it until the user answers. Unrelated children keep going.
- Wait for the answer, act on it once, then return to passive monitoring. Include the open question in every report until it is answered. A second denial on the same issue gets a new message with the new evidence.

## Linear Reporting

The user follows the run in Linear the way a product manager would, without opening this session. `$linear-reporting` owns how issues are organised and how every comment and update is written. Read it once at run start, with the two writing skills it names. This run's duties:

- **At planning:** for every issue the run owns, fill empty fields only: milestone, type label, priority, and a blocked-by relation for any dependency that exists only in prose. Name an issue with no project, or a project with no milestones, in the first report; do not move or rewrite it.
- **Workpads:** each child keeps the one workpad comment on its issue, as the block in its brief says. At completion, read the workpad as part of verifying that Linear reflects reality. If the final report carries a `Workpad` section because the child could not reach Linear, post or update the comment yourself.
- **Discovered work:** search Linear for each item a final report lists as newly discovered. File the ones that are real and not duplicates as new issues in the same project: unassigned, in the team's backlog status, related to the issue that found them, with the `Found during work` label (`Follow-up` for a review or post-merge finding). Filing is not dispatching; the run's backlog is still what the user requested.
- **Decisions:** when a Sandbox Denials or Stalled Work question, or another decision for the user, concerns an issue, also post the decision request on that issue and label it, as `$linear-reporting` describes. When the user answers in this session, record the answer in that comment's thread and remove the label. This session stays the only place the user answers.
- **Project updates:** at each Report trigger, decide whether the project is due an update under `$linear-reporting` (its health changed, a milestone completed, a decision opened, the run ended, or a day passed since the last one) and post it before the chat report. Take the health from its rules: a stalled, failed, or blocked child or an open decision on the current milestone is At risk, never On track.

None of this is a reason to message a child or to wait on one. If the Linear tools are unavailable, say so once in the report and continue the run.

## Guardrails

- Without `--automerge`, stop at draft PRs for human review. With it, the selected merge actor follows the verified procedure above; required human reviews still apply. Never mark issues done on a child's claim alone.
- One issue per child; a child that discovers extra work reports it for triage instead of expanding scope.
- No mid-task coordination. The orchestrator never grants slots, permissions, or approvals to a running child, and a child never waits on the orchestrator or another child. Everything a child needs is in its brief.
- No silent loops and no silent workarounds. A stalled issue or a sandbox denial goes to the user with options and a recommendation, never to another round of messages.
- Keep Linear mutations minimal and within `$linear-claim-work` and `$linear-reporting` rules. Add only the bounded prerequisite repairs justified above; do not otherwise restructure the epic.
- Leave nothing dangling: at the end, every created thread is archived or reported, and any worktree the app does not clean up itself is reported.

## Report

At meaningful completions or blocker changes, and at the end, return: the epic, base branch, completion mode, and verification mode; a table of issue → worker model → thread or session id → branch → PR → status (with merge commit for `merged`); concurrency mode, active count, and effective capacity constraints; ready-frontier size and undispatched issues with reasons; blocked or parked work with resume conditions; any open Sandbox Denials or Stalled Work question; and the next dispatch, review, or merge order. For explicit fixed waves, also report the wave boundary. Keep routine updates concise.

## Composition

- `$linear-claim-work` owns the claim, duplicate, and ownership-conflict gates per issue.
- `$linear-reporting` owns how Linear is organised and written: issue fields and labels, the workpad comment, decision requests, and project status updates.
- `$ultragoal` may wrap the whole orchestration when the user wants it to survive interruptions; the goal's verifier is the backlog state plus verified draft PRs or, with `--automerge`, verified merges into `main`, and this skill defines the loop.
- `$adversarial-review` may gate an individual child's PR when the user requests it; the child runs it inside its own thread against its own PR and closes the findings before reporting. The orchestrator never runs it on a child's behalf.
- `$test-audit` owns the testing policy; the Worker Testing Guidance block is its condensed form and the completion audit applies it to each PR.
