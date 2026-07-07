# DayPilot — A Secure Multi-Agent Personal Concierge

**Track:** Concierge Agents
**Course:** 5-Day AI Agents Intensive Vibe Coding Course (Google x Kaggle)

## One-line pitch
DayPilot is a personal concierge that gives you a morning briefing, captures
tasks from a brain-dump, and drafts messages on your behalf — while keeping
your personal data (contacts, schedule, health/finance mentions) private by
default and never taking a real-world action without your sign-off.

## Concepts demonstrated (4 of the required 3+)

| # | Concept | Where |
|---|---------|-------|
| 1 | **Multi-agent system (ADK)** | `agents/agent.py` — a root `daypilot_concierge` LlmAgent routes to three specialist sub-agents: `schedule_agent`, `task_agent`, `drafting_agent` |
| 2 | **MCP server** | `mcp_server/server.py` — a custom FastMCP server exposing calendar/task/note tools as the single source of truth, connected to every agent via `McpToolset` |
| 3 | **Agent Skills** | `skills/morning_briefing/SKILL.md`, `skills/task_triage/SKILL.md` — reusable, versioned playbooks the agents follow |
| 4 | **Security features** | `security/guardrails.py` — PII redaction, audit logging, a human-in-the-loop confirmation gate for any side-effect action, and a prompt-injection scanner for data the agent reads (e.g. a poisoned calendar invite) |

## Architecture

```
                 ┌─────────────────────────┐
                 │   daypilot_concierge     │   (root LlmAgent — router)
                 └────────────┬─────────────┘
              ┌───────────────┼────────────────┐
              ▼               ▼                ▼
     schedule_agent      task_agent      drafting_agent
              │               │                │
              └───────────────┼────────────────┘
                               ▼
                     McpToolset (shared)
                               │
                               ▼
                  mcp_server/server.py  (FastMCP)
                    - get_todays_schedule
                    - list_tasks / add_task / complete_task
                    - save_note (PII-redacted)
                    - find_free_slot
                               │
                               ▼
                   security/guardrails.py
              (redaction, audit log, confirmation gate,
                     injection scanner)
                               │
                               ▼
                    demo_data/*.json  (local "personal data")
```

Each sub-agent's `instruction` encodes the relevant Agent Skill directly
(`morning_briefing` for `schedule_agent`, `task_triage` for `task_agent`),
so the skill files double as both documentation and the source of truth
the instructions were written from.

## Why this design
- **One MCP server, many agents.** Personal data access is centralized in
  one auditable place instead of being duplicated across agent code —
  the same server could back a completely different agent framework later.
- **Security close to the data, not the prompt.** PII redaction happens
  inside the MCP tool (`add_task`, `save_note`) before anything is
  persisted, so it can't be skipped by a bad prompt or a different agent.
- **Nothing is sent without a human.** `drafting_agent` only ever writes
  *drafts* to storage; the `McpToolset(require_confirmation=...)` flag and
  `security.guardrails.require_confirmation()` gate any tool that would
  have a real-world side effect (e.g. an eventual `send_message` tool).
- **Data is not trusted just because an agent reads it.** Calendar/task
  text is scanned for injected instructions before the agent acts on it,
  so a maliciously-titled calendar invite can't hijack the agent.

## Project layout
```
daypilot/
├── agents/agent.py        # root_agent + 3 sub-agents (ADK)
├── mcp_server/server.py   # custom MCP server (calendar/tasks/notes)
├── security/guardrails.py # redaction, audit log, confirmation gate, injection scan
├── skills/
│   ├── morning_briefing/SKILL.md
│   └── task_triage/SKILL.md
├── demo.py                # runs the tool + security layer end-to-end, no API key needed
└── requirements.txt
```

## Running it

Install dependencies:
```bash
pip install -r requirements.txt
```

**Quick verification (no API key needed)** — exercises every tool and every
security control end to end:
```bash
python demo.py
```

**Full multi-agent system (needs a Gemini API key):**
```bash
export GOOGLE_API_KEY=your_key_here
adk web agents     # browser UI
# or
adk run agents     # CLI
```

Try prompts like:
- *"What's on my plate today?"* → routes to `schedule_agent`
- *"Remind me to call the plumber and pay rent by Friday"* → routes to `task_agent`
- *"Draft a message to my landlord about the leak"* → routes to `drafting_agent`

## What I'd add with more time
- A real calendar/email MCP integration (Google Calendar / Gmail MCP servers)
  instead of the local JSON demo store.
- A `SequentialAgent` pipeline for a "plan my week" flow that chains
  scheduling → task triage → drafting.
- Per-tool rate limiting and a stricter allow-list for `drafting_agent`'s
  recipients.
