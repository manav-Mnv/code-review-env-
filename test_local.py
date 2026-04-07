#!/usr/bin/env python3
"""
test_local.py — Run this before submitting to verify everything works.
Tests all 3 tasks across multiple cases with various agent quality levels.
"""

import json
import sys
import time
from pathlib import Path

# Add server to path
sys.path.insert(0, str(Path(__file__).parent / "server"))

from env import CodeReviewEnv, TASK_CONFIG
from graders import grade_review
from models import BugReport, CodeReviewAction

PASS = 0
FAIL = 0


def check(condition: bool, message: str) -> None:
    global PASS, FAIL
    if condition:
        print(f"  ✅ PASS — {message}")
        PASS += 1
    else:
        print(f"  ❌ FAIL — {message}")
        FAIL += 1


def section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


# ---------------------------------------------------------------------------
# Test 1: Environment instantiation
# ---------------------------------------------------------------------------
section("1. Environment Instantiation")

for task_name in TASK_CONFIG:
    try:
        env = CodeReviewEnv(task_name=task_name, seed=0)
        check(True, f"Task '{task_name}' created OK")
    except Exception as e:
        check(False, f"Task '{task_name}' failed: {e}")

try:
    env = CodeReviewEnv(task_name="nonexistent")
    check(False, "Should have raised ValueError for unknown task")
except ValueError:
    check(True, "ValueError raised for unknown task name")


# ---------------------------------------------------------------------------
# Test 2: reset() returns valid observation
# ---------------------------------------------------------------------------
section("2. reset() — Observation Validity")

for task_name in TASK_CONFIG:
    env = CodeReviewEnv(task_name=task_name, seed=42)
    obs, info = env.reset()

    check(obs.code_snippet != "", f"[{task_name}] code_snippet is non-empty")
    check(obs.language == "python", f"[{task_name}] language is python")
    check(obs.step_number == 0, f"[{task_name}] step_number starts at 0")
    check(obs.max_steps > 0, f"[{task_name}] max_steps > 0")
    check(obs.difficulty in ("easy", "medium", "hard"), f"[{task_name}] difficulty valid")
    check(obs.task_id != "", f"[{task_name}] task_id non-empty")
    check("task" in info, f"[{task_name}] info contains task key")


# ---------------------------------------------------------------------------
# Test 3: step() — reward range [0, 1]
# ---------------------------------------------------------------------------
section("3. step() — Reward in [0.0, 1.0]")

# Perfect agent
perfect_easy = CodeReviewAction(
    bugs_found=[
        BugReport(line=3, bug_type="syntax", severity="high",
                  description="Missing colon after for statement in loop",
                  fix_suggestion="Add colon: for n in nums:"),
        BugReport(line=5, bug_type="runtime", severity="medium",
                  description="ZeroDivisionError when nums list is empty",
                  fix_suggestion="Check if nums is empty before dividing"),
    ],
    overall_verdict="request_changes",
    review_summary="Found syntax and runtime bugs.",
)

# Empty agent (no bugs found)
empty_action = CodeReviewAction(
    bugs_found=[],
    overall_verdict="approve",
    review_summary="Looks good to me.",
)

# Spammy agent (tons of false positives)
spam_action = CodeReviewAction(
    bugs_found=[
        BugReport(line=i, bug_type="logic", severity="high",
                  description=f"Fake bug {i}",
                  fix_suggestion="Fix it")
        for i in range(10)
    ],
    overall_verdict="request_changes",
    review_summary="Found many issues.",
)

for action, label in [
    (perfect_easy, "perfect agent"),
    (empty_action, "empty agent"),
    (spam_action, "spam agent"),
]:
    env = CodeReviewEnv(task_name="syntax-detection", seed=42)
    env.reset()
    obs, reward, done, info = env.step(action)
    check(0.0 <= reward <= 1.0, f"[{label}] reward={reward:.4f} in [0,1]")
    check("reward_breakdown" in info, f"[{label}] reward_breakdown in info")


# ---------------------------------------------------------------------------
# Test 4: state() returns valid state
# ---------------------------------------------------------------------------
section("4. state() — State Validity")

env = CodeReviewEnv(task_name="logic-error-detection", seed=1)
state_before = env.state()
check(state_before.get("status") == "not_started", "state before reset = not_started")

env.reset()
state_after = env.state()
check("task_name" in state_after, "state after reset has task_name")
check(state_after["done"] == False, "done=False after reset")
check(state_after["step"] == 0, "step=0 after reset")


# ---------------------------------------------------------------------------
# Test 5: Full episode — done flag works correctly
# ---------------------------------------------------------------------------
section("5. Full Episode — done flag & max_steps")

env = CodeReviewEnv(task_name="syntax-detection", seed=42)
env.reset()
done = False
step_count = 0
max_steps = TASK_CONFIG["syntax-detection"]["max_steps"]

while not done:
    obs, reward, done, info = env.step(empty_action)
    step_count += 1
    if step_count > max_steps + 2:
        break

check(done == True, f"Episode terminates (step_count={step_count})")
check(step_count <= max_steps, f"Terminated within max_steps ({step_count} <= {max_steps})")


# ---------------------------------------------------------------------------
# Test 6: Reward determinism — same action gives same reward
# ---------------------------------------------------------------------------
section("6. Grader Determinism")

rewards = []
for _ in range(5):
    env = CodeReviewEnv(task_name="security-audit", seed=7)
    env.reset()
    obs, reward, done, info = env.step(
        CodeReviewAction(
            bugs_found=[
                BugReport(line=6, bug_type="security", severity="critical",
                          description="SQL Injection vulnerability in query string interpolation",
                          fix_suggestion="Use parameterized query with ? placeholder")
            ],
            overall_verdict="request_changes",
            review_summary="SQL injection found.",
        )
    )
    rewards.append(reward)

check(len(set(rewards)) == 1, f"Deterministic grader: all rewards equal {rewards[0]:.4f}")


# ---------------------------------------------------------------------------
# Test 7: All 3 tasks run end-to-end with good agent
# ---------------------------------------------------------------------------
section("7. End-to-End — All Tasks")

good_actions = {
    "syntax-detection": CodeReviewAction(
        bugs_found=[
            BugReport(line=3, bug_type="syntax", severity="high",
                      description="Missing colon after for loop statement",
                      fix_suggestion="Add colon after for n in nums"),
            BugReport(line=5, bug_type="runtime", severity="medium",
                      description="ZeroDivisionError when empty list passed",
                      fix_suggestion="if not nums: return 0"),
        ],
        overall_verdict="request_changes",
        review_summary="Two bugs: syntax error and division by zero risk.",
    ),
    "logic-error-detection": CodeReviewAction(
        bugs_found=[
            BugReport(line=2, bug_type="logic", severity="high",
                      description="Off-by-one: right should be len(arr) minus 1",
                      fix_suggestion="right = len(arr) - 1"),
            BugReport(line=4, bug_type="logic", severity="high",
                      description="Float division for index: use integer division",
                      fix_suggestion="mid = (left + right) // 2"),
            BugReport(line=8, bug_type="logic", severity="high",
                      description="Infinite loop: left = mid never advances pointer",
                      fix_suggestion="left = mid + 1"),
        ],
        overall_verdict="request_changes",
        review_summary="Binary search has off-by-one, float division, and infinite loop bugs.",
    ),
    "security-audit": CodeReviewAction(
        bugs_found=[
            BugReport(line=6, bug_type="security", severity="critical",
                      description="SQL Injection: unsanitized user input in query. Attacker can inject arbitrary SQL.",
                      fix_suggestion="Use parameterized query: cursor.execute with ? placeholder"),
            BugReport(line=4, bug_type="resource", severity="medium",
                      description="Connection never closed — resource leak",
                      fix_suggestion="Use context manager: with sqlite3.connect as conn"),
        ],
        overall_verdict="request_changes",
        review_summary="Critical SQL injection and resource leak found.",
    ),
}

total_score = 0.0
for task_name, action in good_actions.items():
    env = CodeReviewEnv(task_name=task_name, seed=42)
    env.reset()
    # Force select the 001 cases so the hardcoded test criteria match regardless of dataset size
    if task_name == "syntax-detection":
        env._current_case = [c for c in env.cases if c["id"] == "easy_001"][0]
    elif task_name == "logic-error-detection":
        env._current_case = [c for c in env.cases if c["id"] == "medium_001"][0]
    elif task_name == "security-audit":
        env._current_case = [c for c in env.cases if c["id"] == "hard_001"][0]
    
    obs, reward, done, info = env.step(action)
    total_score += reward
    check(reward >= 0.5, f"[{task_name}] good agent scores >= 0.5 (got {reward:.4f})")

avg = total_score / 3
check(avg >= 0.6, f"Average score across tasks >= 0.6 (got {avg:.4f})")


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
section("TEST SUMMARY")
total = PASS + FAIL
print(f"\n  Passed: {PASS}/{total}")
print(f"  Failed: {FAIL}/{total}")

if FAIL == 0:
    print("\n  🎉 ALL TESTS PASSED — Ready to submit!")
    sys.exit(0)
else:
    print(f"\n  ⚠️  {FAIL} test(s) failed — fix before submitting.")
    sys.exit(1)
