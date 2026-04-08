"""
api.py
------
Single Responsibility : define all FastAPI routes (HTTP layer only).
No SQL, no tool logic, no agent construction — delegates everything to
agent_builder and db modules.

Run:
    uvicorn api:app --host 0.0.0.0 --port 8000 --reload
"""

import uuid
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent_builder import (
    append_turns,
    build_agent,
    build_message_with_context,
    create_session,
    delete_session,
    get_session_history,
)
from config import MODEL_ID, logger
from db import run_query

# ── App setup ─────────────────────────────────────────────────────────────────

app = FastAPI(title="MFG Intelligence API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],        # tighten in production
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Pydantic models ───────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message:    str
    session_id: Optional[str] = None
    model_id:   Optional[str] = None

class ChatResponse(BaseModel):
    response:   str
    session_id: str
    tool_calls: list[str] = []

class NewSessionResponse(BaseModel):
    session_id: str

# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    """Liveness check — also verifies DB connectivity."""
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@app.post("/session/new", response_model=NewSessionResponse)
def new_session():
    """Create a new empty conversation session."""
    sid = create_session()
    return {"session_id": sid}


@app.get("/session/{session_id}/history")
def session_history(session_id: str):
    """Return the full conversation history for a session."""
    return {
        "session_id": session_id,
        "history":    get_session_history(session_id),
    }


@app.delete("/session/{session_id}")
def remove_session(session_id: str):
    """Delete a session and its history."""
    delete_session(session_id)
    return {"deleted": session_id}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    """
    Main chat endpoint.
    - Creates a session automatically if session_id is not provided.
    - Injects recent conversation history as context.
    - Delegates to the Strands agent for reasoning + tool calls.
    """
    session_id = req.session_id or create_session()
    model_id   = req.model_id   or MODEL_ID

    logger.info("Chat  session=%s  model=%s  msg='%s'",
                session_id, model_id, req.message)

    full_message = build_message_with_context(session_id, req.message)

    try:
        agent  = build_agent(model_id)
        result = agent(full_message)
        response_text = str(result)
    except Exception as exc:
        logger.exception("Agent error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    append_turns(session_id, req.message, response_text)

    return ChatResponse(
        response=response_text,
        session_id=session_id,
    )


@app.get("/lines")
def list_lines():
    """Return all production lines — used by the frontend for dropdowns."""
    try:
        rows = run_query(
            "SELECT line_id, plant_name, department_name, line_name "
            "FROM ProductionLines ORDER BY line_name"
        )
        return {"lines": rows}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
