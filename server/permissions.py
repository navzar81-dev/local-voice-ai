"""Human-in-the-Loop (HITL) permission policy and first-setup configuration."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

PermissionMode = Literal["allow", "ask", "deny"]
VALID_MODES: set[str] = {"allow", "ask", "deny"}

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
PERMISSIONS_FILE = CONFIG_DIR / "permissions.json"

PERMISSION_CATALOG: list[dict[str, str]] = [
    {
        "key": "web_search",
        "label": "Web Search & Webpage Reading (Agent-Reach)",
        "description": "Search the web, read public URLs, and fetch YouTube/GitHub info.",
        "default": "allow",
        "risk": "low",
    },
    {
        "key": "memory",
        "label": "Local Memory & Notes (SQLite FTS5)",
        "description": "Save and recall personal notes locally in models/memory.db.",
        "default": "allow",
        "risk": "low",
    },
    {
        "key": "open_url",
        "label": "Open URLs in Browser",
        "description": "Launch websites in your default desktop browser.",
        "default": "ask",
        "risk": "medium",
    },
    {
        "key": "file_write",
        "label": "Write Files (Sandboxed Workspace)",
        "description": "Create or update files inside local-voice-ai/workspace/.",
        "default": "ask",
        "risk": "high",
    },
    {
        "key": "run_shell",
        "label": "Run Local Shell Commands",
        "description": "Execute PowerShell commands on your machine.",
        "default": "ask",
        "risk": "critical",
    },
]

DEFAULT_PERMISSIONS: dict[str, PermissionMode] = {
    item["key"]: item["default"] for item in PERMISSION_CATALOG  # type: ignore[misc]
}

_YES_RE = re.compile(
    r"\b(yes|yeah|yep|yup|confirm|confirmed|approve|approved|go ahead|do it|proceed|ok|okay|sure)\b",
    re.IGNORECASE,
)
_NO_RE = re.compile(
    r"\b(no|nope|nah|cancel|cancelled|deny|denied|stop|abort|don't|do not|nevermind|never mind)\b",
    re.IGNORECASE,
)


def is_configured() -> bool:
    """Return True if the user has completed the initial permissions setup."""
    return PERMISSIONS_FILE.exists()


def load_permissions() -> dict[str, PermissionMode]:
    """Load saved permissions, falling back to safe defaults for any missing key."""
    perms: dict[str, PermissionMode] = dict(DEFAULT_PERMISSIONS)
    if PERMISSIONS_FILE.exists():
        try:
            raw = json.loads(PERMISSIONS_FILE.read_text(encoding="utf-8"))
            for key in perms:
                val = raw.get(key)
                if val in VALID_MODES:
                    perms[key] = val
        except Exception:
            pass
    return perms


def save_permissions(updates: dict[str, str]) -> dict[str, PermissionMode]:
    """Validate and persist human permission choices to config/permissions.json."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    merged = load_permissions()
    for key, val in updates.items():
        if key in merged and val in VALID_MODES:
            merged[key] = val  # type: ignore[assignment]
    PERMISSIONS_FILE.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return merged


def parse_confirmation(text: str) -> Literal["yes", "no", "unknown"]:
    """Interpret a spoken or typed reply to a pending HITL confirmation."""
    if _NO_RE.search(text):
        return "no"
    if _YES_RE.search(text):
        return "yes"
    return "unknown"
