"""
inference.py — Baseline inference script for Code Review OpenEnv.
===================================================================
MANDATORY environment variables:
    API_BASE_URL   The API endpoint for the LLM.
    MODEL_NAME     The model identifier to use for inference.
    HF_TOKEN       Your Hugging Face / API key.
    LOCAL_IMAGE_NAME (optional) Docker image name if using from_docker_image()

STDOUT FORMAT (strict):
    [START] task=<task_name> env=<benchmark> model=<model_name>
    [STEP]  step=<n> action=<action_str> reward=<0.00> done=<true|false> error=<msg|null>
    [END]   success=<true|false> steps=<n> score=<0.000> rewards=<r1,r2,...>
"""

import json
import os
import textwrap
from typing import List, Optional

import requests
from openai import OpenAI

# ---------------------------------------------------------------------------
# Environment config — MANDATORY pattern per competition rules
# ---------------------------------------------------------------------------
API_BASE_URL = os.getenv("API_BASE_URL", "https://router.huggingface.co/v1")
MODEL_NAME = os.getenv("MODEL_NAME", "Qwen/Qwen2.5-72B-Instruct")
HF_TOKEN = os.getenv("HF_TOKEN")
LOCAL_IMAGE_NAME = os.getenv("LOCAL_IMAGE_NAME")

BENCHMARK = "code-review-env"
MAX_STEPS = 8
TEMPERATURE = 0.3  # Lower temp for more deterministic reviews
MAX_TOKENS = 800
SUCCESS_SCORE_THRESHOLD = 0.5

TASKS = [
    "syntax-detection",
    "logic-error-detection",
    "security-audit",
]

# HF Space base URL — set via env or default to localhost for local testing
SPACE_URL = os.getenv("SPACE_URL", "http://localhost:7860")

SYSTEM_PROMPT = textwrap.dedent("""
You are an expert, meticulous code reviewer. You will be given a Python code snippet that contains one or more bugs.

Your job is to deeply analyze the code step-by-step:
1. Identify ALL bugs in the code (search for syntax, logic, off-by-one errors, infinite loops, resource leaks, injection vulnerabilities, path traversals).
2. Rate each bug's severity: low | medium | high | critical
3. Classify each bug's type: syntax | logic | runtime | security | performance | resource
4. Provide a clear, precise description of each bug using technical terms (e.g., "SQL Injection", "off-by-one error").
5. Suggest a concrete fix for each bug including the exact replacement code.

You MUST respond with valid JSON ONLY. No markdown, no explanation outside the JSON.

Response format:
{
  "bugs_found": [
    {
      "line": <line_number_int>,
      "bug_type": "<syntax|logic|runtime|security|performance|resource>",
      "severity": "<low|medium|high|critical>",
      "description": "<clear technical description of the bug>",
      "fix_suggestion": "<concrete fix code here>"
    }
  ],
  "overall_verdict": "<approve|request_changes|needs_discussion>",
  "review_summary": "<1-3 sentence summary of the review>"
}
""").strip()



# ---------------------------------------------------------------------------
# Logging — exact format required by competition
# ---------------------------------------------------------------------------

def log_start(task: str, env: str, model: str) -> None:
    print(f"[START] task={task} env={env} model={model}", flush=True)


def log_step(step: int, action: str, reward: float, done: bool, error: Optional[str]) -> None:
    error_val = error if error else "null"
    done_val = str(done).lower()
    # Truncate action for log readability
    action_short = action[:120].replace("\n", " ") if action else "null"
    print(
        f"[STEP] step={step} action={action_short!r} reward={reward:.2f} "
        f"done={done_val} error={error_val}",
        flush=True,
    )


def log_end(success: bool, steps: int, score: float, rewards: List[float]) -> None:
    rewards_str = ",".join(f"{r:.2f}" for r in rewards)
    print(
        f"[END] success={str(success).lower()} steps={steps} "
        f"score={score:.3f} rewards={rewards_str}",
        flush=True,
    )


# ---------------------------------------------------------------------------
# Environment HTTP client — uses env_id session tracking
# ---------------------------------------------------------------------------

def env_reset(task: str) -> tuple:
    """Returns (env_id, observation dict)"""
    resp = requests.post(
        f"{SPACE_URL}/reset",
        json={"task": task},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["env_id"], data.get("observation", {})


def env_step(env_id: str, action_dict: dict) -> dict:
    """Send action with env_id. Returns step result dict."""
    resp = requests.post(
        f"{SPACE_URL}/step",
        json={"env_id": env_id, "action": action_dict},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# LLM inference
# ---------------------------------------------------------------------------

def build_prompt(obs: dict) -> str:
    code = obs.get("code_snippet", "")
    language = obs.get("language", "python")
    step = obs.get("step_number", 1)
    feedback = obs.get("previous_feedback", "")
    hint = obs.get("hint", "")

    parts = [
        f"Language: {language}",
        f"Step: {step}",
        "",
        "Code to review:",
        "```",
        code,
        "```",
    ]
    if feedback:
        parts += ["", f"Previous feedback: {feedback}"]
    if hint:
        parts += ["", f"Hint: {hint}"]
    parts += ["", "Review the code and respond with JSON only."]
    return "\n".join(parts)


def get_model_action(client: OpenAI, obs: dict) -> dict:
    """Call the LLM and parse its JSON response into a CodeReviewAction dict."""
    user_prompt = build_prompt(obs)
    try:
        completion = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            stream=False,
        )
        text = (completion.choices[0].message.content or "").strip()
        # Strip markdown fences if model adds them
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        action_dict = json.loads(text)
        # Validate required keys exist
        if "bugs_found" not in action_dict:
            action_dict["bugs_found"] = []
        if "overall_verdict" not in action_dict:
            action_dict["overall_verdict"] = "request_changes"
        if "review_summary" not in action_dict:
            action_dict["review_summary"] = "Review completed."
        return action_dict
    except Exception as exc:
        print(f"[DEBUG] Model error: {exc}", flush=True)
        # Fallback minimal valid action
        return {
            "bugs_found": [],
            "overall_verdict": "needs_discussion",
            "review_summary": "Unable to complete review due to model error.",
        }


# ---------------------------------------------------------------------------
# Run one task episode
# ---------------------------------------------------------------------------

def run_task(client: OpenAI, task_name: str) -> tuple:
    """Run one full episode for a task. Returns (success, steps, score, rewards)."""
    rewards: List[float] = []
    steps_taken = 0
    score = 0.0
    success = False
    max_total_reward = MAX_STEPS * 1.0  # max reward per step is 1.0

    log_start(task=task_name, env=BENCHMARK, model=MODEL_NAME)

    try:
        env_id, obs = env_reset(task_name)
        done = False

        for step in range(1, MAX_STEPS + 1):
            if done:
                break

            action_dict  = get_model_action(client, obs)
            action_str   = json.dumps(action_dict, separators=(",", ":"))
            error_msg    = None

            try:
                result = env_step(env_id, action_dict)
                obs    = result.get("observation", {})
                reward = float(result.get("reward", 0.0))
                done   = bool(result.get("done", False))
            except Exception as e:
                error_msg = str(e)[:200]
                reward = 0.0
                done   = True

            rewards.append(reward)
            steps_taken = step
            log_step(step=step, action=action_str, reward=reward, done=done, error=error_msg)

            if done:
                break

        score   = min(max(sum(rewards) / max_total_reward, 0.0), 1.0)
        success = score >= SUCCESS_SCORE_THRESHOLD

    except Exception as exc:
        print(f"[DEBUG] Task episode error: {exc}", flush=True)

    log_end(success=success, steps=steps_taken, score=score, rewards=rewards)
    return success, steps_taken, score, rewards


# ---------------------------------------------------------------------------
# Main — run all 3 tasks
# ---------------------------------------------------------------------------

def main() -> None:
    client = OpenAI(base_url=API_BASE_URL, api_key=HF_TOKEN or "dummy_key_for_local_testing")

    all_success = True
    for task_name in TASKS:
        success, steps, score, rewards = run_task(client, task_name)
        if not success:
            all_success = False

    print(
        f"[SUMMARY] all_tasks_passed={str(all_success).lower()} "
        f"tasks={len(TASKS)}",
        flush=True,
    )


if __name__ == "__main__":
    main()
