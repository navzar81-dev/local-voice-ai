"""Local Voice AI Action Tools: Agent-Reach, SQLite FTS5 Memory, and HITL-gated local actions."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import webbrowser
from pathlib import Path
from typing import Any

import httpx

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
WORKSPACE_DIR = BASE_DIR / "workspace"
MEMORY_DB = MODELS_DIR / "memory.db"
AGENT_REACH_EXE = BASE_DIR / ".venv" / "Scripts" / "agent-reach.exe"

TOOL_CATEGORY: dict[str, str] = {
    "web_search": "web_search",
    "read_webpage": "web_search",
    "remember_note": "memory",
    "recall_notes": "memory",
    "open_url": "open_url",
    "write_workspace_file": "file_write",
    "run_local_command": "run_shell",
}

TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the internet for up-to-date facts, news, or documentation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_webpage",
            "description": "Read the main text content of a webpage, GitHub repo, or YouTube URL.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "Full HTTP/HTTPS URL"},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remember_note",
            "description": "Save a personal note, fact, or reminder to local offline memory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Short note title"},
                    "content": {"type": "string", "description": "Note details to remember"},
                },
                "required": ["title", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recall_notes",
            "description": "Search saved personal notes in local offline memory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Keywords to search for"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "open_url",
            "description": "Open a URL in the user's desktop web browser.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "HTTP/HTTPS URL to open"},
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_workspace_file",
            "description": "Create or overwrite a text file inside the sandboxed workspace folder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "Relative file name, e.g. notes.txt"},
                    "content": {"type": "string", "description": "Text content to write"},
                },
                "required": ["filename", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_local_command",
            "description": "Run a PowerShell command on the user's local computer.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "PowerShell command to execute"},
                },
                "required": ["command"],
            },
        },
    },
]


def _get_memory_conn() -> sqlite3.Connection:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(MEMORY_DB)
    conn.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts
        USING fts5(title, content, created_at UNINDEXED)
        """
    )
    return conn


def remember_note(title: str, content: str) -> str:
    with _get_memory_conn() as conn:
        conn.execute(
            "INSERT INTO notes_fts (title, content, created_at) VALUES (?, ?, datetime('now'))",
            (title.strip(), content.strip()),
        )
        conn.commit()
    return f"Saved note '{title.strip()}' to local memory."


def recall_notes(query: str) -> str:
    tokens = [t for t in query.strip().split() if t.isalnum()]
    fts_query = " OR ".join(tokens) if tokens else query.strip()
    with _get_memory_conn() as conn:
        rows = conn.execute(
            "SELECT title, content, created_at FROM notes_fts WHERE notes_fts MATCH ? ORDER BY rank LIMIT 5",
            (fts_query,),
        ).fetchall()
    if not rows:
        return "No matching notes found in local memory."
    return "\n".join(f"- {t} ({dt}): {c}" for t, c, dt in rows)


def _run_agent_reach(args: list[str], timeout: int = 25) -> str | None:
    if not AGENT_REACH_EXE.exists():
        return None
    try:
        proc = subprocess.run(
            [str(AGENT_REACH_EXE), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()[:3000]
    except Exception:
        pass
    return None


def web_search(query: str) -> str:
    out = _run_agent_reach(["search", query])
    if out:
        return out
    return f"Web search unavailable offline or Agent-Reach returned no results for: {query}"


def read_webpage(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return "Invalid URL: must start with http:// or https://"
    out = _run_agent_reach(["read", url])
    if out:
        return out
    try:
        resp = httpx.get(url, timeout=10.0, follow_redirects=True)
        resp.raise_for_status()
        return resp.text[:2500]
    except Exception as exc:
        return f"Could not fetch URL: {exc}"


def open_url(url: str) -> str:
    if not url.startswith(("http://", "https://")):
        return "Invalid URL: must start with http:// or https://"
    webbrowser.open(url)
    return f"Opened {url} in your default browser."


def write_workspace_file(filename: str, content: str) -> str:
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    target = (WORKSPACE_DIR / filename).resolve()
    if not str(target).startswith(str(WORKSPACE_DIR.resolve())):
        return "Blocked: filename must stay inside workspace/."
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Wrote {len(content)} characters to workspace/{target.relative_to(WORKSPACE_DIR.resolve())}."


def run_local_command(command: str) -> str:
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", command],
        capture_output=True,
        text=True,
        timeout=20,
    )
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    if proc.returncode != 0:
        return f"Command exited with {proc.returncode}: {err or out}"
    return out[:2000] if out else "Command completed with no output."


def describe_action(name: str, args: dict[str, Any]) -> str:
    """Return a concise spoken description of an action for HITL confirmation."""
    if name == "run_local_command":
        return f"run the command: {args.get('command', '')}"
    if name == "write_workspace_file":
        return f"write the file {args.get('filename', '')} in your workspace"
    if name == "open_url":
        return f"open {args.get('url', '')} in your browser"
    return f"execute {name} with {json.dumps(args)}"


def execute_tool(name: str, args: dict[str, Any]) -> str:
    """Dispatch a validated tool call."""
    if name == "web_search":
        return web_search(str(args.get("query", "")))
    if name == "read_webpage":
        return read_webpage(str(args.get("url", "")))
    if name == "remember_note":
        return remember_note(str(args.get("title", "Note")), str(args.get("content", "")))
    if name == "recall_notes":
        return recall_notes(str(args.get("query", "")))
    if name == "open_url":
        return open_url(str(args.get("url", "")))
    if name == "write_workspace_file":
        return write_workspace_file(str(args.get("filename", "note.txt")), str(args.get("content", "")))
    if name == "run_local_command":
        return run_local_command(str(args.get("command", "")))
    return f"Unknown tool: {name}"
