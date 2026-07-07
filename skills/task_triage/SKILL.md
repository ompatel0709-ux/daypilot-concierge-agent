---
name: task-triage
description: Use this skill when the user brain-dumps things they need to do, asks to "add a task", "remind me to...", or wants their task list organized/prioritized.
---

# Task Triage

## When to use
Trigger when the user mentions something they need to do ("remind me to
call the plumber"), or asks to review/organize their task list.

## Steps
1. Extract discrete action items from the user's message. Split compound
   requests into separate tasks.
2. Before saving, redact obvious personal contact details (phone numbers,
   emails) — the MCP `add_task` and `save_note` tools already redact on
   the server side, but never echo raw PII back in chat either.
3. Assign a priority (low/medium/high) based on stated urgency/deadlines
   in the user's message. Default to medium if unclear.
4. Call `add_task(title, priority)` for each item via the MCP toolset.
5. Confirm back to the user with a short bullet list of what was added.
6. If the user asks to mark something done, call `complete_task(task_id)`
   and confirm.

## Guardrails
- Adding/completing tasks is a low-risk action and does not require the
  confirmation gate.
- Do not fabricate task IDs — only ones returned by `list_tasks` or
  `add_task` are valid.
