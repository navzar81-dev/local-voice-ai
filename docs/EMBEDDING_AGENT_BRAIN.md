# Embedding Agent-Reach, Hermes Memory & HITL Permissions Into Another Project

This guide explains how to transfer the **action + memory + safety** layer from `local-voice-ai` into any other Python (FastAPI / Ollama / OpenAI-compatible) project.

---

## What You Get

| Component | Source / Pattern | What It Adds to Your Project |
| :--- | :--- | :--- |
| **Web & Media Reach** | [`Panniantong/Agent-Reach`](https://github.com/Panniantong/Agent-Reach) | Zero-API-key `web_search` and `read_webpage` (web pages, GitHub repos, YouTube transcripts). |
| **Persistent Offline Memory** | [`NousResearch/hermes-agent`](https://github.com/NousResearch/hermes-agent) pattern | Local **SQLite FTS5** full-text memory (`remember_note`, `recall_notes`) with zero external DB. |
| **Human-in-the-Loop (HITL) Gate** | [`n8n-io/nod`](https://github.com/n8n-io/nod) pattern | First-run **Human Choices** config (`allow` / `ask` / `deny`) and mandatory confirmation before critical actions (`open_url`, `write_workspace_file`, `run_local_command`). |

---

## 1. Install Dependencies in Your Target Project

Add `Agent-Reach` (and `httpx` if not already present) to your target project's virtual environment:

```powershell
.\.venv\Scripts\pip.exe install "git+https://github.com/Panniantong/Agent-Reach.git" httpx
```

Or add this line to your target `requirements.txt`:

```text
git+https://github.com/Panniantong/Agent-Reach.git
```

---

## 2. Copy the Core Modules

Copy these two self-contained files from `local-voice-ai/server/` into your target project's backend folder (e.g., `app/` or `server/`):

1. `server/permissions.py` — Defines `PERMISSION_CATALOG`, `load_permissions()`, `save_permissions()`, `is_configured()`, and `parse_confirmation()`.
2. `server/tools.py` — Defines `TOOLS_SCHEMA`, `TOOL_CATEGORY`, `describe_action()`, and `execute_tool()`.

### Path Adjustments (If Your Folder Layout Differs)

In both `permissions.py` and `tools.py`, check these top-level constants:

```python
BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"      # Stores memory.db
WORKSPACE_DIR = BASE_DIR / "workspace" # Sandboxed folder for write_workspace_file
CONFIG_DIR = BASE_DIR / "config"       # Stores permissions.json
```

In `tools.py`, `AGENT_REACH_EXE` points to `.venv/Scripts/agent-reach.exe` (Windows). On macOS/Linux, update it to:

```python
AGENT_REACH_EXE = BASE_DIR / ".venv" / "bin" / "agent-reach"
```

Add these to your target project's `.gitignore` so user-specific permissions and sandboxed files stay local:

```gitignore
config/permissions.json
workspace/
models/memory.db
```

---

## 3. Wire the Tool-Calling & HITL Loop

### A. Expose the First-Setup Permissions Endpoints (FastAPI)

```python
from fastapi import Body
from fastapi.responses import JSONResponse
from permissions import PERMISSION_CATALOG, is_configured, load_permissions, save_permissions

@app.get("/api/permissions")
async def get_permissions():
    return JSONResponse({
        "configured": is_configured(),
        "permissions": load_permissions(),
        "catalog": PERMISSION_CATALOG,
    })

@app.post("/api/permissions")
async def update_permissions(payload: dict[str, str] = Body(...)):
    saved = save_permissions(payload)
    return JSONResponse({"configured": True, "permissions": saved})
```

On frontend startup, fetch `GET /api/permissions`. If `configured === false`, display your Human Choices modal and `POST /api/permissions` with the user's selections (`"allow"`, `"ask"`, or `"deny"`).

### B. Pass `TOOLS_SCHEMA` to Ollama & Gate Execution

```python
import json
import httpx
from permissions import load_permissions, parse_confirmation
from tools import TOOL_CATEGORY, TOOLS_SCHEMA, describe_action, execute_tool

# 1. If a critical action is waiting for approval, check the user's reply first:
if pending_action is not None:
    decision = parse_confirmation(user_text)
    if decision == "yes":
        result = execute_tool(pending_action["name"], pending_action["args"])
        pending_action = None
        # Append {"role": "tool", "content": result} to history and generate final reply
    elif decision == "no":
        pending_action = None
        # Reply: "Okay, I cancelled that action."

# 2. Call Ollama with tools enabled (use trust_env=False to bypass local proxy timeouts):
async with httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=10.0), trust_env=False) as client:
    resp = await client.post(
        f"{OLLAMA_URL}/api/chat",
        json={"model": LLM_MODEL, "messages": history, "tools": TOOLS_SCHEMA, "stream": False},
    )
    msg = resp.json().get("message", {})

# 3. Enforce policy for any requested tool call:
for tc in msg.get("tool_calls") or []:
    fn = tc["function"]
    name = fn["name"]
    args = json.loads(fn["arguments"]) if isinstance(fn["arguments"], str) else fn["arguments"]
    category = TOOL_CATEGORY.get(name, "run_shell")
    policy = load_permissions().get(category, "ask")

    if policy == "deny":
        # Tell LLM: f"Permission denied: {category} is disabled."
        break
    if policy == "ask":
        pending_action = {"name": name, "args": args, "description": describe_action(name, args)}
        # Pause and ask user: f"I'd like to {pending_action['description']}. Say yes to approve, or no to cancel."
        break
    # policy == "allow"
    result = execute_tool(name, args)
    # Append {"role": "tool", "content": result} to history and generate final spoken/text reply
```

---

## 4. Recommended Model & Windows Runtime Tips

- **Tool-Calling LLM:** `qwen2.5:1.5b` (lightweight CPU) or `qwen2.5:3b` / `qwen3:4b` (stronger multi-tool reasoning).
- **Integrated GPU / Windows Hang Fix:** Always set `OLLAMA_VULKAN=0` before starting `ollama serve` on Windows machines without a discrete NVIDIA GPU.
- **Localhost Proxy Fix:** Always pass `trust_env=False` to `httpx.AsyncClient` when calling `http://127.0.0.1:...` so corporate/system proxies don't intercept local traffic.

---

## 5. Verify After Embedding

Run a quick check in your target project (matching `tests/test_actions.py`):
1. `GET /api/permissions` returns all 5 categories with `run_shell` and `file_write` defaulting to `"ask"`.
2. `tools.remember_note("test", "hello world")` + `tools.recall_notes("hello")` returns the saved note.
3. `tools.write_workspace_file("../escape.txt", "x")` returns `"Blocked..."`.
4. Triggering a `"ask"` tool pauses and waits for `parse_confirmation("yes")` or UI `Approve` before executing.
