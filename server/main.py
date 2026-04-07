"""
main.py — FastAPI server exposing the Code Review OpenEnv environment.
Endpoints: POST /reset, POST /step, GET /state, GET /health

Session management: Each /reset creates a UUID-keyed session (env_id).
All subsequent /step and /state calls must include env_id to route to the
correct environment.  This ensures multiple concurrent evaluators never
collide.
"""

import os
import uuid
from typing import Any, Dict

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import inference
from openai import OpenAI

from env import CodeReviewEnv, TASK_CONFIG
from models import CodeReviewAction

app = FastAPI(
    title="Code Review OpenEnv",
    description="An OpenEnv-compliant environment for AI agents to learn code review.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Session store: env_id -> CodeReviewEnv
# ---------------------------------------------------------------------------
MAX_SESSIONS = 200  # auto-prune when exceeded to prevent memory leak

_sessions: Dict[str, CodeReviewEnv] = {}


def _prune_sessions() -> None:
    """Remove oldest done sessions first, then oldest overall, to stay under limit."""
    if len(_sessions) <= MAX_SESSIONS:
        return
    # Sort by done first (done=True before False), then by creation order
    to_remove = sorted(
        _sessions.keys(),
        key=lambda k: (not (_sessions[k]._state is not None and _sessions[k]._state.done)),
    )
    while len(_sessions) > MAX_SESSIONS and to_remove:
        del _sessions[to_remove.pop(0)]


# ---------------------------------------------------------------------------
# Global exception handlers — unified JSON error responses
# ---------------------------------------------------------------------------

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": f"HTTP {exc.status_code}", "detail": str(exc.detail)},
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": "Internal Server Error", "detail": str(exc)},
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/static/index.html")

@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "env": "code-review-env", "version": "1.0.0"}


@app.post("/reset")
def reset(body: Dict[str, Any] = {}) -> Dict[str, Any]:
    """
    Reset the environment and create a new session.
    Body (optional): {"task": "syntax-detection" | "logic-error-detection" | "security-audit"}
    Returns: {"env_id": "<uuid>", "observation": {...}, "info": {...}}
    """
    task_name = body.get("task", "syntax-detection") if body else "syntax-detection"
    if task_name not in TASK_CONFIG:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown task '{task_name}'. Valid: {list(TASK_CONFIG.keys())}",
        )

    env_id = str(uuid.uuid4())
    env = CodeReviewEnv(task_name=task_name)
    obs, info = env.reset()
    _sessions[env_id] = env
    _prune_sessions()

    return {
        "env_id": env_id,
        "observation": obs.model_dump(),
        "info": info,
    }


@app.post("/step")
def step(body: Dict[str, Any] = {}) -> Dict[str, Any]:
    """
    Take a step in the environment.
    Body: {"env_id": "<uuid>", "action": {CodeReviewAction JSON}}
    """
    env_id = body.get("env_id")
    action_data = body.get("action", body)  # fallback: treat whole body as action

    if not env_id or env_id not in _sessions:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid or missing env_id '{env_id}'. Call /reset first.",
        )

    env = _sessions[env_id]

    try:
        action = CodeReviewAction(**action_data) if isinstance(action_data, dict) else action_data
        obs, reward, done, info = env.step(action)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "observation": obs.model_dump(),
        "reward": reward,
        "done": done,
        "info": info,
    }

@app.post("/evaluate-ai")
def evaluate_ai(body: Dict[str, Any] = {}) -> Dict[str, Any]:
    env_id = body.get("env_id")
    if not env_id or env_id not in _sessions:
        raise HTTPException(status_code=400, detail="Invalid env_id")
    
    env = _sessions[env_id]
    if env._state is None or env._state.done:
        raise HTTPException(status_code=400, detail="Episode finished or not started")
        
    state = env.state()
    obs_dict = {
        "code_snippet": state["current_code"],
        "language": state["language"],
        "step_number": state["step"],
    }
    
    hf_token = os.getenv("HF_TOKEN") or inference.HF_TOKEN or "dummy_for_local"
    client = OpenAI(base_url=inference.API_BASE_URL, api_key=hf_token)
    action_dict = inference.get_model_action(client, obs_dict)
    
    try:
        action = CodeReviewAction(**action_dict)
        obs, reward, done, info = env.step(action)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
        
    return {
        "action": action_dict,
        "reward": reward,
        "done": done
    }


@app.get("/state")
def state(env_id: str = None) -> Dict[str, Any]:
    """
    Return environment state.
    Query param: ?env_id=<uuid>  (optional — returns all sessions if omitted)
    """
    if env_id:
        if env_id not in _sessions:
            raise HTTPException(status_code=404, detail=f"Session '{env_id}' not found.")
        return _sessions[env_id].state()

    # Return all active sessions
    all_states = {}
    for sid, env in _sessions.items():
        all_states[sid] = env.state()
    if not all_states:
        return {"status": "no_active_environment"}
    return all_states


@app.get("/tasks")
def list_tasks() -> Dict[str, Any]:
    """List all available tasks."""
    return {
        "tasks": [
            {
                "name": name,
                "difficulty": cfg["difficulty"],
                "max_steps": cfg["max_steps"],
            }
            for name, cfg in TASK_CONFIG.items()
        ]
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.getenv("PORT", 7860))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
