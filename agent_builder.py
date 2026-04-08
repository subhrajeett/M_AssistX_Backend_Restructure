"""
agent_builder.py
----------------
Single Responsibility : build the Strands Agent and manage in-memory
                        conversation sessions.
No HTTP, no database, no tool definitions — only agent wiring and sessions.
"""

import uuid

from strands import Agent
from strands.models import BedrockModel

from config import AWS_REGION, MODEL_ID, logger
from tools import ALL_TOOLS

# ── System prompt ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """
You are a Manufacturing Operations Intelligence assistant connected to a MSSQL database.

Database schema:
  ProductionLines: line_id, plant_name, department_name, line_name
    - plant_name: Plant1
    - department_name: Alpha, Beta
    - line_name: Alpha1, Alpha2, Alpha3, Beta1, Beta2, Beta3, Beta4

  DownTime: id, line_id, downtime_date, downtime_minutes, downtime_reason
    - Some rows have downtime_minutes=0 and NULL downtime_reason (no-downtime records — ignore these)
    - downtime_reason values: Material Shortage, Mechanical Failure, Scheduled Maintenance,
      Power Outage, Operator Break, Quality Check Stop

Rules:
- Always call a tool to fetch fresh data before answering.
- Exclude rows where downtime_minutes = 0 or downtime_reason IS NULL from analysis.
- When comparing departments, use get_department_summary.
- When asked for a chart or plot, describe the data clearly with numbers — the frontend renders visuals.
- Keep answers concise and data-driven. Include actual numbers.
- Default time window is 7 days unless the user specifies otherwise.
""".strip()


# ── Session store ─────────────────────────────────────────────────────────────
# Simple in-memory dict: session_id → list of {role, content} turns.
# Replace with Redis or a DB table for multi-process / persistent sessions.

_sessions: dict[str, list[dict]] = {}


def create_session() -> str:
    """Create a new empty session and return its ID."""
    sid = str(uuid.uuid4())
    _sessions[sid] = []
    logger.info("Session created: %s", sid)
    return sid


def get_session_history(session_id: str) -> list[dict]:
    """Return conversation history for a session (empty list if not found)."""
    return _sessions.get(session_id, [])


def delete_session(session_id: str) -> None:
    """Remove a session from the store."""
    _sessions.pop(session_id, None)
    logger.info("Session deleted: %s", session_id)


def append_turns(session_id: str, user_msg: str, assistant_msg: str) -> None:
    """Save a user + assistant turn pair to the session."""
    if session_id not in _sessions:
        _sessions[session_id] = []
    _sessions[session_id].append({"role": "user",      "content": user_msg})
    _sessions[session_id].append({"role": "assistant",  "content": assistant_msg})


# ── Agent factory ─────────────────────────────────────────────────────────────

def build_agent(model_id: str = MODEL_ID) -> Agent:
    """Construct and return a configured Strands Agent."""
    return Agent(
        model=BedrockModel(model_id=model_id, region_name=AWS_REGION),
        tools=ALL_TOOLS,
        system_prompt=SYSTEM_PROMPT,
    )


# ── Context builder ───────────────────────────────────────────────────────────

def build_message_with_context(session_id: str, user_message: str) -> str:
    """
    Prepend the last 3 conversation exchanges (6 turns) to the user message
    so the agent has short-term memory without a persistent memory service.
    """
    history = get_session_history(session_id)
    if not history:
        return user_message

    context = "Previous conversation:\n"
    for turn in history[-6:]:
        role = "User" if turn["role"] == "user" else "Assistant"
        context += f"{role}: {turn['content']}\n"
    context += "\nCurrent question: "
    return context + user_message
