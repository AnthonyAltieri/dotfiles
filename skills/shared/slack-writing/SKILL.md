---
name: slack-writing
description: Write Slack messages the way the user types them, short and plain. Use before sending, drafting, scheduling, or editing any Slack message or thread reply on the user's behalf, including asks to another team for help, access, or review. Covers wording, what to cut, what to check before asking a team to investigate, and when to draft instead of send.
---

# Slack writing

The readers are coworkers who triage many requests a day. They have said what long agent-written messages cost them: they read one three times to find the ask, the guesses in it did not help, and they could not tell whether a person had approved it. Write so that none of that happens.

## Write it the way the user would type it

- Put the ask or the answer in the first line.
- No greeting, no thanks, no sign-off, no wave emoji. "Hey team", "Thanks for the quick reply", and "Let me know" all go.
- Use plain words. Use a technical term only when no shorter plain phrase says the same thing. Real names of services, repos, and tools are fine.
- Make it as short as a message typed by hand. An ask is usually one line and a link.
- Use bullets when there is more than one link, option, or step. No headers and no bold section labels.
- Keep the user's casual register. Do not polish it into formal sentences.

## Cut what the reader cannot use

Keep what is broken or needed, one example link, what was already checked or tried, and the ask. Cut the rest:

- Guesses at the cause without evidence. "It may be X, Y, or Z" reads like a help page.
- Why the user cannot fix it. Ask for the thing: "can someone with org admin check the actions settings?"
- Every affected repo, run, or timestamp. Give one example and say there are others.
- Anything the linked page already says.

## Check before asking a team to investigate

A report that skips an obvious check makes the reader do it. Before drafting a problem report or a request to investigate, look where the answer may already be:

- Slack: recent announcements and earlier reports of the same problem, in that channel and the engineering announcement channels.
- GitHub: recent changes to the repo, workflow, or config involved.
- Telemetry, with the `observe` skill, when a service is involved.
- The status page of every vendor in the path, including the less obvious ones such as the CI runner provider.

If a check answers the question, tell the user and do not draft. Otherwise say what was checked in one short line of the message.

When the problem still needs digging, offer the user the other route the team prefers: start a thread in the channel, tag the Claude app there, drive the debugging in the open, and bring in people once it is clearly theirs. The team can then see what was asked and what was found.

## Draft or send

- Draft by default with the Slack draft tool. Send only when the user asked, in this turn, for this message to be sent.
- In a team's request channel (a name that starts with `ask-`), always draft, even when asked to send, and tell the user the draft is waiting. People there asked that agents not post, because they cannot tell an approved message from one a background agent sent.
- Never send a message as a side effect of other work.

## Examples

A problem report:

```text
Before:
Hey team :wave: Since about 11:12 PT (19:12 UTC), many CI runs across the org
fail with startup_failure or sit queued and never start. It isn't one repo's
workflow files. The same check.yml that passed at 19:08 UTC fails now, and the
same thing is happening in other repos: <link> <link> <link>
The status page shows all systems operational, so it may be an org-level
setting, a runner group, or a billing limit. Reading the org policy needs admin
access, which I don't have. Could someone with org admin take a look? Thanks!

After:
actions runs are failing at startup across repos since ~11:10 PT, example: <link>
• github status and the runner provider status are both green
• no CI changes announced today
can someone with org admin check the actions settings?
```

A review request:

```text
Before: Hi! When you have a moment, could you please take a look at this PR? Thank you so much!
After:  can I get a review? <link>
```

A reply:

```text
Before:
Thanks! The first one is covered: the existing connector works for us, so no
new token is needed there. The second has no connector, though, so we still
need one read-only key. Could you create it, or point me to who can?

After:
the connector covers the first one. still need one read-only key for the
second (scopes: a.view, b.view). who can make it?
```
