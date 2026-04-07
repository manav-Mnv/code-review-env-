"""
env.py — Core Code Review OpenEnv environment.
Implements reset() / step() / state() following OpenEnv spec.
"""

import json
import random
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from graders import grade_easy, grade_hard, grade_medium
from models import (
    CodeObservation,
    CodeReviewAction,
    EnvState,
    ReviewRewardInfo,
)

DATA_DIR = Path(__file__).parent / "data"

TASK_CONFIG = {
    "syntax-detection": {
        "difficulty": "easy",
        "data_file": "easy_cases.json",
        "max_steps": 5,
        "grader": grade_easy,
        "hint_after_step": 2,
    },
    "logic-error-detection": {
        "difficulty": "medium",
        "data_file": "medium_cases.json",
        "max_steps": 8,
        "grader": grade_medium,
        "hint_after_step": 3,
    },
    "security-audit": {
        "difficulty": "hard",
        "data_file": "hard_cases.json",
        "max_steps": 10,
        "grader": grade_hard,
        "hint_after_step": 4,
    },
}


def _load_cases(filename: str) -> list:
    path = DATA_DIR / filename
    with open(path) as f:
        return json.load(f)


class CodeReviewEnv:
    """
    OpenEnv-compliant Code Review environment.

    The agent receives a code snippet and must identify bugs,
    rate their severity, and suggest fixes. Rewards are given
    based on detection accuracy, severity rating, and fix quality.
    """

    def __init__(self, task_name: str = "syntax-detection", seed: Optional[int] = None):
        if task_name not in TASK_CONFIG:
            raise ValueError(
                f"Unknown task: {task_name}. "
                f"Choose from: {list(TASK_CONFIG.keys())}"
            )
        self.task_name = task_name
        self.config = TASK_CONFIG[task_name]
        self.cases = _load_cases(self.config["data_file"])
        self.rng = random.Random(seed)

        # Will be set in reset()
        self._state: Optional[EnvState] = None
        self._current_case: Optional[Dict[str, Any]] = None
        self._found_gt_indices = set()

    # ------------------------------------------------------------------
    # OpenEnv interface
    # ------------------------------------------------------------------

    def reset(self) -> Tuple[CodeObservation, Dict[str, Any]]:
        """Reset environment and return initial observation."""
        case = self.rng.choice(self.cases)
        self._current_case = case
        self._found_gt_indices = set()

        self._state = EnvState(
            task_name=self.task_name,
            difficulty=self.config["difficulty"],
            current_case_id=case["id"],
            current_code=case["code"],
            language=case.get("language", "python"),
            step=0,
            max_steps=self.config["max_steps"],
            done=False,
            total_reward=0.0,
            reward_history=[],
            last_action=None,
            last_reward_info=None,
        )

        obs = self._make_observation(hint=None)
        info = {"task": self.task_name, "case_id": case["id"]}
        return obs, info

    def step(
        self, action: CodeReviewAction
    ) -> Tuple[CodeObservation, float, bool, Dict[str, Any]]:
        """
        Process agent action and return (observation, reward, done, info).
        """
        if self._state is None:
            raise RuntimeError("Call reset() before step()")
        if self._state.done:
            raise RuntimeError("Episode is done. Call reset() to start a new one.")

        self._state.step += 1
        grader_fn = self.config["grader"]
        reward_info: ReviewRewardInfo = grader_fn(action, self._current_case)
        
        # Calculate Incremental Reward: only reward finding *new* bugs
        new_matches = [idx for idx in reward_info.matched_gt_indices if idx not in self._found_gt_indices]
        if reward_info.bugs_expected > 0:
            discovery_bonus = (len(new_matches) / reward_info.bugs_expected) * 0.4
        else:
            discovery_bonus = 0.0
            
        self._found_gt_indices.update(reward_info.matched_gt_indices)

        # Base reward from this step's matching + discovery bonus for new bugs
        # Subtract a small step cost (0.02) to encourage efficiency
        step_cost = 0.02
        reward = reward_info.total_reward + discovery_bonus - step_cost
        reward = max(0.0, min(1.0, reward))

        self._state.total_reward += reward
        self._state.reward_history.append(reward)
        self._state.last_action = action.model_dump()
        self._state.last_reward_info = reward_info.model_dump()

        # Episode ends when:
        # 1. Agent scores perfectly (>= 0.95)
        # 2. Max steps reached
        done = reward >= 0.95 or self._state.step >= self._state.max_steps
        self._state.done = done

        # Provide hint if agent is struggling (low score after N steps)
        hint = None
        if (
            not done
            and self._state.step >= self.config["hint_after_step"]
            and reward < 0.4
        ):
            hint = self._generate_hint()

        # Feedback so agent knows how it did
        feedback = (
            f"Step {self._state.step}: "
            f"Detected {reward_info.correctly_identified}/{reward_info.bugs_expected} bugs. "
            f"Score: {reward:.2f}. "
            f"{'Great job!' if reward >= 0.8 else 'Keep looking — there may be more issues.'}"
        )

        obs = self._make_observation(hint=hint, previous_feedback=feedback)
        info = {
            "reward_breakdown": reward_info.model_dump(),
            "step": self._state.step,
            "done": done,
        }

        return obs, reward, done, info

    def state(self) -> Dict[str, Any]:
        """Return current full environment state."""
        if self._state is None:
            return {"status": "not_started"}
        return self._state.model_dump()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _make_observation(
        self,
        hint: Optional[str] = None,
        previous_feedback: Optional[str] = None,
    ) -> CodeObservation:
        assert self._state is not None
        assert self._current_case is not None
        return CodeObservation(
            code_snippet=self._current_case["code"],
            language=self._current_case.get("language", "python"),
            task_id=self._current_case["id"],
            difficulty=self.config["difficulty"],
            step_number=self._state.step,
            max_steps=self._state.max_steps,
            previous_feedback=previous_feedback,
            hint=hint,
        )

    def _generate_hint(self) -> str:
        """Generate a non-spoiling hint based on bug types present."""
        assert self._current_case is not None
        bugs = self._current_case.get("bugs", [])
        if not bugs:
            return "Look carefully at the code structure."
        bug_types = list({b.get("type", "logic") for b in bugs})
        type_hints = {
            "syntax": "Check for missing punctuation or incorrect syntax.",
            "logic": "Trace through the algorithm step by step with a small example.",
            "runtime": "Consider edge cases: empty inputs, zero values, None.",
            "security": "Think about what a malicious user could send as input.",
            "performance": "Consider the time complexity of data structure lookups.",
            "resource": "Check if all resources are properly acquired and released.",
        }
        hints = [type_hints.get(t, "Look for subtle logical errors.") for t in bug_types]
        return " | ".join(hints)
