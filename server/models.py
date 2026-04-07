"""
models.py — Typed Pydantic models for the Code Review OpenEnv environment.
All action, observation, and reward types are defined here.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Action
# ---------------------------------------------------------------------------

class BugReport(BaseModel):
    line: int = Field(..., description="Line number where the bug is found")
    bug_type: str = Field(..., description="Type: syntax | logic | runtime | security | performance")
    severity: str = Field(..., description="Severity: low | medium | high | critical")
    description: str = Field(..., description="Clear description of the bug")
    fix_suggestion: str = Field(..., description="Suggested fix for the bug")


class CodeReviewAction(BaseModel):
    """
    The action an agent takes when reviewing a code snippet.
    The agent must identify bugs and provide fix suggestions.
    """
    bugs_found: List[BugReport] = Field(
        default_factory=list,
        description="List of bugs found in the code"
    )
    overall_verdict: str = Field(
        ...,
        description="approve | request_changes | needs_discussion"
    )
    review_summary: str = Field(
        ...,
        description="Short summary of the review (1-3 sentences)"
    )


# ---------------------------------------------------------------------------
# Observation
# ---------------------------------------------------------------------------

class CodeObservation(BaseModel):
    """
    What the agent sees at each step.
    """
    code_snippet: str = Field(..., description="The code to review")
    language: str = Field(..., description="Programming language (python, javascript, etc.)")
    task_id: str = Field(..., description="Unique task identifier")
    difficulty: str = Field(..., description="easy | medium | hard")
    step_number: int = Field(..., description="Current step in the episode")
    max_steps: int = Field(..., description="Maximum steps allowed")
    previous_feedback: Optional[str] = Field(
        None,
        description="Feedback from previous step if any"
    )
    hint: Optional[str] = Field(
        None,
        description="Optional hint shown after failed attempt"
    )


# ---------------------------------------------------------------------------
# Reward Info
# ---------------------------------------------------------------------------

class ReviewRewardInfo(BaseModel):
    """
    Detailed breakdown of the reward for transparency.
    """
    bug_detection_score: float = Field(..., description="Score for detecting bugs (0-0.4)")
    severity_score: float = Field(..., description="Score for correct severity rating (0-0.2)")
    fix_quality_score: float = Field(..., description="Score for fix suggestion quality (0-0.3)")
    false_positive_penalty: float = Field(..., description="Penalty for false positives (0 to -0.2)")
    total_reward: float = Field(..., description="Final clamped reward [0.0, 1.0]")
    bugs_found: int = Field(..., description="Number of bugs agent found")
    bugs_expected: int = Field(..., description="Number of bugs actually in code")
    correctly_identified: int = Field(..., description="Number of correctly identified bugs")
    matched_gt_indices: List[int] = Field(default_factory=list, description="Indices of ground truth bugs found")


# ---------------------------------------------------------------------------
# Environment State
# ---------------------------------------------------------------------------

class EnvState(BaseModel):
    """
    Full internal state of the environment.
    """
    task_name: str
    difficulty: str
    current_case_id: str
    current_code: str
    language: str
    step: int
    max_steps: int
    done: bool
    total_reward: float
    reward_history: List[float]
    last_action: Optional[Dict[str, Any]] = None
    last_reward_info: Optional[Dict[str, Any]] = None
