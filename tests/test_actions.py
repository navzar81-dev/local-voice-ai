"""Tests for Human-in-the-Loop (HITL) permissions, FTS5 memory, and local action tools."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "server"))

import app as voice_app  # noqa: E402
import permissions  # noqa: E402
import tools  # noqa: E402


def main() -> None:
    # 1. Test first-setup permissions API & policy persistence
    client = TestClient(voice_app.app)
    resp = client.get("/api/permissions")
    assert resp.status_code == 200
    data = resp.json()
    assert "catalog" in data and len(data["catalog"]) == 5
    assert data["permissions"]["run_shell"] == "ask"
    assert data["permissions"]["file_write"] == "ask"

    # Save custom human choices
    save_resp = client.post(
        "/api/permissions",
        json={"web_search": "allow", "memory": "allow", "open_url": "ask", "file_write": "ask", "run_shell": "deny"},
    )
    assert save_resp.status_code == 200
    assert save_resp.json()["configured"] is True
    assert permissions.load_permissions()["run_shell"] == "deny"

    # 2. Test voice confirmation parser
    assert permissions.parse_confirmation("Yes, go ahead") == "yes"
    assert permissions.parse_confirmation("No, cancel that") == "no"
    assert permissions.parse_confirmation("What is the weather?") == "unknown"

    # 3. Test SQLite FTS5 offline memory (Hermes-Agent pattern)
    msg = tools.remember_note("WiFi Password", "Guest network password is blue-sky-42")
    assert "Saved note" in msg
    recalled = tools.recall_notes("blue sky")
    assert "blue-sky-42" in recalled, f"Expected note in recall, got: {recalled}"

    # 4. Test sandboxed workspace file write & path traversal guard
    blocked = tools.write_workspace_file("../outside.txt", "nope")
    assert "Blocked" in blocked
    ok_write = tools.write_workspace_file("test_note.txt", "hello local voice")
    assert "Wrote" in ok_write
    assert (tools.WORKSPACE_DIR / "test_note.txt").read_text(encoding="utf-8") == "hello local voice"

    # 5. Test local command execution helper
    cmd_out = tools.run_local_command("Write-Output 'hitl-ok'")
    assert "hitl-ok" in cmd_out

    # Clean up test file & reset permissions.json so first-run setup modal appears for user
    (tools.WORKSPACE_DIR / "test_note.txt").unlink(missing_ok=True)
    permissions.PERMISSIONS_FILE.unlink(missing_ok=True)
    print("PASS: All HITL permissions, FTS5 memory, and action tool tests passed!")


if __name__ == "__main__":
    main()
