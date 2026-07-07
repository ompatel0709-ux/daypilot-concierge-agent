"""
DayPilot MCP Server
--------------------
A small Model Context Protocol (MCP) server that exposes a person's
personal data (calendar, tasks, notes) as tools an agent can call.

This is the "system of record" for the Concierge Agent. Keeping this
logic behind an MCP server (rather than baking it into the agent)
means:
  - the same tools can be reused by any MCP-compatible agent/host
  - data access is centralized and auditable in one place
  - security checks (redaction, confirmation flags) live close to the data

Run standalone for testing:
    python server.py
"""
import json
import os
from datetime import datetime, timedelta
from typing import Any

from mcp.server.fastmcp import FastMCP

from security.guardrails import redact_pii, audit_log

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "demo_data")
os.makedirs(DATA_DIR, exist_ok=True)

EVENTS_FILE = os.path.join(DATA_DIR, "calendar.json")
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
NOTES_FILE = os.path.join(DATA_DIR, "notes.json")


def _load(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    with open(path, "r") as f:
        return json.load(f)


def _save(path: str, data: Any) -> None:
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)


def _seed_demo_data() -> None:
    """Populate demo data once, so the project is runnable out of the box."""
    if not os.path.exists(EVENTS_FILE):
        today = datetime.now().date()
        _save(EVENTS_FILE, [
            {"id": "evt1", "title": "1:1 with Priya", "start": f"{today}T09:00", "end": f"{today}T09:30"},
            {"id": "evt2", "title": "Dentist appointment", "start": f"{today}T13:00", "end": f"{today}T14:00"},
            {"id": "evt3", "title": "Project sync", "start": f"{today}T16:00", "end": f"{today}T16:45"},
        ])
    if not os.path.exists(TASKS_FILE):
        _save(TASKS_FILE, [
            {"id": "task1", "title": "Finish Kaggle capstone submission", "done": False, "priority": "high"},
            {"id": "task2", "title": "Pay electricity bill", "done": False, "priority": "medium"},
            {"id": "task3", "title": "Book flight for conference", "done": False, "priority": "low"},
        ])
    if not os.path.exists(NOTES_FILE):
        _save(NOTES_FILE, [])


_seed_demo_data()

mcp = FastMCP("daypilot")


@mcp.tool()
def get_todays_schedule() -> str:
    """Return today's calendar events as JSON."""
    events = _load(EVENTS_FILE, [])
    audit_log("get_todays_schedule", {"count": len(events)})
    return json.dumps(events)


@mcp.tool()
def list_tasks(only_open: bool = True) -> str:
    """List tasks. If only_open is True, only return tasks that are not done."""
    tasks = _load(TASKS_FILE, [])
    if only_open:
        tasks = [t for t in tasks if not t["done"]]
    audit_log("list_tasks", {"only_open": only_open, "count": len(tasks)})
    return json.dumps(tasks)


@mcp.tool()
def add_task(title: str, priority: str = "medium") -> str:
    """Add a new task with a title and optional priority (low/medium/high)."""
    tasks = _load(TASKS_FILE, [])
    new_id = f"task{len(tasks) + 1}"
    task = {"id": new_id, "title": redact_pii(title), "done": False, "priority": priority}
    tasks.append(task)
    _save(TASKS_FILE, tasks)
    audit_log("add_task", {"id": new_id})
    return json.dumps(task)


@mcp.tool()
def complete_task(task_id: str) -> str:
    """Mark a task as done by its id."""
    tasks = _load(TASKS_FILE, [])
    for t in tasks:
        if t["id"] == task_id:
            t["done"] = True
            _save(TASKS_FILE, tasks)
            audit_log("complete_task", {"id": task_id})
            return json.dumps({"status": "ok", "task": t})
    return json.dumps({"status": "not_found", "id": task_id})


@mcp.tool()
def save_note(text: str) -> str:
    """Save a free-text note. PII (emails, phone numbers) is redacted before storage."""
    notes = _load(NOTES_FILE, [])
    clean_text = redact_pii(text)
    entry = {"id": f"note{len(notes) + 1}", "text": clean_text, "created": datetime.now().isoformat()}
    notes.append(entry)
    _save(NOTES_FILE, notes)
    audit_log("save_note", {"id": entry["id"], "redacted": clean_text != text})
    return json.dumps(entry)


@mcp.tool()
def find_free_slot(duration_minutes: int = 30) -> str:
    """Find the next free slot today of at least duration_minutes, between 9am-6pm."""
    events = sorted(_load(EVENTS_FILE, []), key=lambda e: e["start"])
    today = datetime.now().date()
    day_start = datetime.combine(today, datetime.min.time()) + timedelta(hours=9)
    day_end = datetime.combine(today, datetime.min.time()) + timedelta(hours=18)

    busy = [(datetime.fromisoformat(e["start"]), datetime.fromisoformat(e["end"])) for e in events]
    busy.sort()

    cursor = day_start
    for start, end in busy:
        if (start - cursor).total_seconds() / 60 >= duration_minutes:
            audit_log("find_free_slot", {"found": cursor.isoformat()})
            return json.dumps({"slot_start": cursor.isoformat(), "slot_end": (cursor + timedelta(minutes=duration_minutes)).isoformat()})
        cursor = max(cursor, end)

    if (day_end - cursor).total_seconds() / 60 >= duration_minutes:
        audit_log("find_free_slot", {"found": cursor.isoformat()})
        return json.dumps({"slot_start": cursor.isoformat(), "slot_end": (cursor + timedelta(minutes=duration_minutes)).isoformat()})

    audit_log("find_free_slot", {"found": None})
    return json.dumps({"slot_start": None, "slot_end": None, "message": "No free slot found today"})


if __name__ == "__main__":
    mcp.run()
