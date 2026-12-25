---
name: linear-reporting
description: Keep Linear readable as a product manager's view of agent work. Covers how issues, projects, milestones, labels, priority, and dates are organised, what each agent writes and where (issue descriptions, the one workpad comment per issue, decision requests, project and initiative status updates with a health), and how that text is written so it is short and free of jargon. Use whenever an agent files or edits a Linear issue, posts a Linear comment or status update, or reports orchestrated work to Linear, including from `$spawn-orchestrator` and `$root-orchestrator` and when the user asks for a status update, a ticket, or a clearer view of what the agents are doing. Do not use to find or claim an issue; `$linear-claim-work` owns that.
---

# Linear reporting

The reader of everything this skill produces is a product manager who has not seen the code or the session. They open Linear to answer four questions in under a minute: what shipped, what is in flight, what is at risk, and what they have to decide. Write and organise so that Linear answers those questions without a chat transcript beside it.

Two things follow from that reader, and most of this skill is a consequence of them:

- **State, not history.** Say what is true now. A list of what an agent did, in order, makes the reader work out the state themselves.
- **Fewer, better writes.** Each new comment or update is another thing to read. Edit the one place a fact belongs before you add a second place.

Use the connected Linear tools for every read and write. `$linear-claim-work` owns finding, creating, and claiming an issue; this skill governs what the issue then says and how the work is reported.

## Read the writing skills first

Before the first Linear write of a session, read `technical-writing/SKILL.md` and `unslop/SKILL.md`. They are deployed beside this skill (`~/.claude/skills/` or `~/.codex/skills/`). Neither can be invoked as a skill, so read the files. Apply every layer of `technical-writing` except Diátaxis, as it says for pull request descriptions, and run the `unslop` patterns over the text before you save it.

A few rules matter more in Linear than in docs:

- **Lead with the state.** The first sentence of a description, comment, or update must still be useful if it is the only one read.
- **Use the product's words.** Name a thing the way the user would say it out loud. Put a module, crate, flag, or internal nickname in agent notes, or explain it in a clause the first time ("the purge step, which deletes erased rows for good"). Keep a common technical word when the plain version would be longer or vaguer: "background worker" beats "off the main screen thread".
- **Describe an issue before you cite it.** "The restart fix (RUN-2698)", not "RUN-2698" alone. Linear links an issue key by itself. Give a pull request its full URL, once.
- **Give numbers, dates, and owners.** "45 seconds, under the 60-second limit", "Friday, January 8", "waiting on Anthony". Never "soon", "significant", or "good progress".
- **Stay inside the length limits below.** When a text runs over, cut the least important fact. Do not compress the sentences into fragments.

## How the work is organised

| Level | Holds | Rule |
|---|---|---|
| Initiative | A goal that spans projects | Read by the user for the widest view. Do not create one without being asked. |
| Project | One deliverable with an end | Every planned issue belongs to exactly one. |
| Milestone | A meaningful stage of a project | Every issue in a project has one. Milestone progress is the percentage the reader watches. |
| Issue | One piece of work, one owner, one pull request | Split anything larger. |
| Sub-issue | A part of an issue that ships separately | Rare. Prefer a second issue with a relation. |

Record every dependency as a blocked-by relation, never only in prose. Schedulers and the reader both read relations.

### Fields

- **Priority:** the built-in field. Set it on every issue you file. Reserve Urgent for the user.
- **Dates:** target dates belong on projects and milestones. Give an issue a due date only for a real outside deadline. If every issue has a date, an overdue one tells the reader nothing.
- **Estimates and cycles:** leave them alone unless the team already uses them.
- **Status:** resolve the team's statuses by type and move the issue when its state changes: started when work begins, the review status when a pull request is open (if the team has one), completed when the work is merged and verified. If the GitHub integration already moved it, leave it.

### Labels

Read the team's labels before applying any, and choose from what exists. Do not create, rename, or retire a label; that is the user's decision. Each issue you file gets:

- **One type label.** Use the workspace's own set, for example `Bug`, `Feature`, `Improvement`.
- **One origin label, when the issue was not planned.** `Found during work` for something a worker discovered, `Follow-up` for something left by a review or a merge. Planned issues carry no origin label. The split shows the user how much work the agents are finding against how much they are delivering.
- **`Needs decision`**, only while the issue waits on the user. See Decisions.

If an origin label or `Needs decision` does not exist, do the work without it, and tell the user once which labels are missing and what they are for.

### Fill gaps, do not restructure

When you are handed existing issues, fill empty fields (milestone, type label, priority, a missing blocked-by relation you have verified). Do not change a field a person set, move an issue between projects, or rewrite a title or description someone else wrote. When an issue has no project or the project has no milestones, say so in your report and carry on.

## What an issue says

**Title.** The outcome, starting with a verb, in about eight words or fewer. It has to make sense in a list beside fifty others. "Stop restarts from refusing writes for over a minute", not "Fix double backlog read in catch-up path".

**Description.** At most about 60 words above the agent notes:

```markdown
<One to three sentences: what changes for the user or the system, and why now.>

## Done when

- <A check a non-engineer can follow.>
- <Two to four in total.>

+++ Agent notes

<Everything an implementing agent needs and the product manager does not: the ticket
contract (acceptance criteria mapped to their checks, threat model, non-goals,
invariants), owned paths, file lists, reproduction steps, source links.>

+++
```

The collapsed section is how one issue serves both readers. The implementing agent reads all of it; the product manager reads the part above it. Do not invent a product decision to fill a gap. Write the open question into the description and raise it as a decision.

## The workpad: one comment per issue

Whoever implements an issue keeps exactly one comment on it, the workpad, and edits that comment in place. It is the reader's answer to "where is this one?", and it is the handoff if another agent resumes the work. A stream of progress comments buries both.

Find the workpad before creating one: list the issue's comments and look for the one that starts with `**Workpad**`. Keep its comment id for later edits.

```markdown
**Workpad** · <Working | In review | Blocked | Done> · <session or run name> · <date and time of this edit>

<One or two sentences: what is true now, in plain words.>

- [x] <Plan step, written as an outcome>
- [ ] <Three to six steps>

**Decisions**
- <What was chosen, and why, in one line each.>

**Links:** <pull request URL>

**Verified:** <How the result was checked, once it has been.>
```

Edit it when the state changes, not on a timer: when the plan is set, when the pull request opens, when the work is blocked, and when it is done. Four or five edits over an issue's life is normal. Delete lines that stopped being true, because the workpad is not a log. Omit a section that has nothing in it.

A workpad never has an agent-notes section, a command list, log lines or commit hashes. Test commands and their output go in the pull request; Verified says in one sentence what was checked and that it passed, with a link.

Keep it to about 120 words. State each fact in one section only: a number given in the opening sentences does not return under Verified. Once the pull request is open, the checklist has done its job for the reader, so cut it down to the steps that remain.

`worker-block.md`, beside this file, is the same rule written for a worker brief.

## Decisions the user has to make

A decision is the one case that earns a new comment, because a comment with a mention reaches the user's Linear inbox.

1. Post a new comment on the issue that mentions the user: the question in one sentence, the options in one line each with what each costs, and your recommendation marked as such. About 80 words.
2. Add the `Needs decision` label. Record the block as a blocked-by relation if another issue causes it.
3. When the user answers, reply in that comment's thread with the answer and its date, remove the label, and add a line to the workpad's Decisions.

A decision an agent made by itself goes in the workpad's Decisions, with no mention and no label. Mention the user only when they have to act.

## Project status updates

A project update is a health and a short note. The orchestrator that runs a project's work writes them. Linear's own team describes a good one as "almost like a tweet": part summary of the past, part educated guess about the future.

**When.** Post one when the health changes, when a milestone completes, when a decision for the user opens, and when the run ends. Otherwise post at most one a day while work is in flight, and fold the merges since the last update into it. Read the latest update first. If nothing a product manager would care about has changed, do not post. To correct an update from the last hour, edit it.

**Health.** Decide it from these rules, not from how the work feels. Linear flags a project whose last update said On track and then went quiet, so an unearned On track hides trouble twice.

| Health | When |
|---|---|
| Off track | The current milestone's target date will be missed on present evidence, or work on its critical path has had no way forward for more than a day. |
| At risk | A decision for the user is open and current-milestone work waits on it; or a worker on the current milestone is stalled, failed, or blocked; or newly found work grew the current milestone by more than about a fifth; or the target date holds only if nothing else slips. |
| On track | None of the above. |

When the health is not On track, the first sentence says why and what would restore it.

**Shape.** About 120 words at most. Open with one or two sentences that carry the news. Then use only the labelled lines that have content:

```markdown
<What changed since the last update and what it means for the date or the goal.>

**Shipped:** <Outcomes, not pull request counts. Key in parentheses after each.>
**In flight:** <What is being worked on now.>
**Blocked:** <What is stuck, on what, and what happens about it. Omit when nothing is.>
**Next:** <What starts next.>
**Needs you:** <The decision, and where to answer. Omit when nothing is needed.>
```

Linear already shows milestone percentages and date changes beside each update. Do not repeat them. Explain them. When newly found work joins the current milestone, name it in a clause and say what it would have cost the user, because scope that grows silently is how a date slips.

Two examples, with invented projects. They show the register, not wording to copy.

> *Health: On track*
>
> Restarts now accept writes within 46 seconds in the worst case, under the 60-second limit, so the last blocker to switching retention on is gone.
>
> **Shipped:** Catch-up reads the backlog once instead of twice (RUN-2698).
> **In flight:** The purge and completion steps, the last chain before the format lock.
> **Next:** Re-check the lock date once both land. It stays Friday, January 8.

> *Health: At risk*
>
> The paper terminal cannot place orders until the loss limits are chosen, and two of the three workers on this milestone now wait on that choice. Answering today keeps the December 18 target.
>
> **Shipped:** The order ticket and the chart, both behind the preview flag.
> **In flight:** The recorder that replays a session after a restart.
> **Needs you:** Pick the three loss-limit values on the limits issue (QUANT-3135). I recommend the conservative set.

## Initiative updates

An initiative update is for the reader who watches several projects. Whoever watches across orchestrators writes it, at most once a day and when a project's health changes.

Build it from the projects' latest updates; do not re-derive state from sessions. About 80 words: one sentence on the initiative as a whole, then one line for each project whose health or outlook changed, then every decision that waits on the user across the projects, with where to answer. Leave out projects with no news. The initiative's health is the worst health among the projects on its critical path.

## Before you save

Read the text once as the product manager. Does the first sentence stand alone? Is there a word they would have to look up? Is it inside the limit? Is anything said here already said in a place they will also read? Then save, and read the saved record back to confirm it landed where you meant.
