#!/usr/bin/env python3
"""UserPromptSubmit hook: put the message rules next to the newest message.

In a long session CLAUDE.md is hours and hundreds of thousands of tokens away, and the
session copies the habits of its own earlier messages instead. This keeps the few rules
Anthony has had to repeat most within reach. Keep it short: it is added on every turn.
"""
import json
import sys

RULES = """Rules for the chat message you send at the end of this turn, not for ticket or pull request text, which keeps its own format and word limit. They outrank how earlier messages in this session were written.
- Answer what he asked first, at the length he asked for. If he asked something narrow, answer only that; the rules below are for when something needs him, not a reason to add more.
- Anthony has forgotten everything above. If something needs him, say what it is, why it matters, what each option does to him, what a top quant fund would do and what you recommend, all in plain words. A step letter, plan name, PR number or "the gap" never carries the meaning. If you cannot explain it from what you know, look it up first. For a step he does by hand, say what he will physically do, when and for how long.
- In the trading repo, do not ask to mark ready, merge or queue a PR this session owns whose checks and reviews passed, unless he said to keep it a draft. That is a standing yes; an older "needs his yes" no longer applies. Say you are merging it, and merge it.
- Do not ask about work that costs nothing and can be undone. Take the option you would recommend, do it and report it. Always ask first about money, live trading capital, a new architecture, deleting what cannot be rebuilt, frozen research rules, his taste in a design, or a step only he can do.
- Leave out asks he has already answered or put off. One he has not answered that holds up work goes in again as one or two full sentences, with what to reply; never "still waiting on the question above".
- Times in US Eastern. Every pull request as a full link, also inside the question about it."""

try:
    json.load(sys.stdin)
except ValueError:
    sys.exit(0)
print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": RULES}}))
