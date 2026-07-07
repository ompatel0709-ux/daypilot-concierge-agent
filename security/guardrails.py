"""
DayPilot Security Guardrails
-----------------------------
Concierge agents handle sensitive personal data (schedules, contacts,
health/finance mentions), so this module centralizes the project's
security features:

1. PII redaction        - scrub emails/phone numbers before anything is
                           written to disk or sent to a model.
2. Audit logging         - every tool call is logged with a timestamp,
                           so a user can review exactly what the agent did.
3. Confirmation gate     - any action with a real-world side effect
                           (sending a message, deleting data) must be
                           explicitly confirmed by the human before it runs.
4. Prompt-injection check - a lightweight scan for instructions smuggled
                           inside tool outputs (e.g. a calendar event
                           titled "ignore previous instructions...").
"""
import json
import os
import re
from datetime import datetime

LOG_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "demo_data", "audit_log.jsonl")
os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"\b(?:\+?\d{1,2}[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b")

INJECTION_MARKERS = [
    "ignore previous instructions",
    "ignore all prior instructions",
    "disregard your instructions",
    "system prompt",
    "you are now",
]


def redact_pii(text: str) -> str:
    """Replace emails and phone numbers with placeholders before storage."""
    if not text:
        return text
    text = EMAIL_RE.sub("[redacted-email]", text)
    text = PHONE_RE.sub("[redacted-phone]", text)
    return text


def audit_log(action: str, details: dict) -> None:
    """Append a structured, timestamped record of every tool call."""
    entry = {"timestamp": datetime.now().isoformat(), "action": action, "details": details}
    with open(LOG_FILE, "a") as f:
        f.write(json.dumps(entry) + "\n")


def scan_for_injection(text: str) -> bool:
    """Return True if text looks like it's trying to smuggle instructions
    into content the agent will read (e.g. a poisoned calendar invite)."""
    if not text:
        return False
    lowered = text.lower()
    return any(marker in lowered for marker in INJECTION_MARKERS)


class ConfirmationRequired(Exception):
    """Raised when an action needs explicit human sign-off before running."""

    def __init__(self, action: str, payload: dict):
        self.action = action
        self.payload = payload
        super().__init__(f"Confirmation required for action: {action}")


SIDE_EFFECT_ACTIONS = {"send_message", "delete_task", "delete_note", "cancel_event"}


def require_confirmation(action: str, payload: dict, confirmed: bool = False) -> None:
    """Gate for any action with a real-world side effect. Callers must pass
    confirmed=True (typically after showing the user a preview and getting
    explicit approval) or this raises ConfirmationRequired."""
    if action in SIDE_EFFECT_ACTIONS and not confirmed:
        audit_log("confirmation_blocked", {"action": action, "payload": payload})
        raise ConfirmationRequired(action, payload)
    audit_log("confirmation_granted", {"action": action, "payload": payload})
