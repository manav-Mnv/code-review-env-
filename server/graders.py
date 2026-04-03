"""
graders.py — Deterministic graders for the Code Review environment.
Each grader evaluates an agent's review against ground truth.
All scores are in [0.0, 1.0].
"""

from typing import Any, Dict, List

from models import BugReport, CodeReviewAction, ReviewRewardInfo


# ---------------------------------------------------------------------------
# Keyword matching helpers
# ---------------------------------------------------------------------------

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3, "critical": 4}

BUG_TYPE_KEYWORDS: Dict[str, List[str]] = {
    "syntax": ["colon", "parenthes", "syntax", "indent", "bracket", "semicolon"],
    "logic": ["logic", "off-by-one", "infinite loop", "wrong", "incorrect", "condition",
              "operator", "division", "index", "boundary", "float", "integer"],
    "runtime": ["zerodi", "indexerror", "typeerror", "attributeerror", "empty", "none",
                "runtime", "exception", "crash"],
    "security": ["injection", "sql", "xss", "ssti", "command", "shell", "hash",
                 "password", "md5", "salt", "yaml", "deserializ", "sanitiz",
                 "arbitrary", "exploit", "attack", "vulnerab", "unsafe"],
    "performance": ["o(n)", "o(n^2)", "inefficient", "slow", "set", "lookup",
                    "quadratic", "linear", "performance"],
    "resource": ["leak", "close", "connection", "context manager", "with statement"],
}


def _keywords_match(text: str, keywords: List[str]) -> bool:
    text_lower = text.lower()
    return any(kw in text_lower for kw in keywords)


def _bug_matches_ground_truth(reported: BugReport, ground_truth: Dict[str, Any]) -> bool:
    """
    Check if a reported bug meaningfully matches a ground truth bug.
    Uses keyword matching on description — fully deterministic.
    """
    gt_type = ground_truth.get("type", "")
    gt_desc = ground_truth.get("description", "").lower()
    gt_fix = ground_truth.get("fix", ground_truth.get("correct_fix", "")).lower()

    rep_desc = reported.description.lower()
    rep_fix = reported.fix_suggestion.lower()
    rep_type = reported.bug_type.lower()

    # Type must roughly match
    type_match = (
        rep_type == gt_type
        or gt_type in rep_type
        or rep_type in gt_type
    )

    # Description must share meaningful keywords
    gt_keywords = [w for w in gt_desc.split() if len(w) > 4]
    desc_overlap = sum(1 for kw in gt_keywords if kw in rep_desc)
    desc_match = desc_overlap >= max(1, len(gt_keywords) // 4)

    # Fix must mention at least one keyword from the ground truth fix
    fix_keywords = [w for w in gt_fix.split() if len(w) > 4]
    fix_match = any(kw in rep_fix for kw in fix_keywords) if fix_keywords else True

    return type_match and desc_match


def _severity_close(reported_sev: str, gt_sev: str) -> float:
    """Return 1.0 for exact match, 0.5 for adjacent, 0.0 for far off."""
    r = SEVERITY_RANK.get(reported_sev.lower(), 0)
    g = SEVERITY_RANK.get(gt_sev.lower(), 0)
    diff = abs(r - g)
    if diff == 0:
        return 1.0
    elif diff == 1:
        return 0.5
    return 0.0


# ---------------------------------------------------------------------------
# Core grader
# ---------------------------------------------------------------------------

def grade_review(
    action: CodeReviewAction,
    ground_truth_bugs: List[Dict[str, Any]],
) -> ReviewRewardInfo:
    """
    Grade a code review action against ground truth.

    Scoring breakdown:
      - Bug detection:      up to 0.40
      - Severity accuracy:  up to 0.20
      - Fix quality:        up to 0.30
      - False pos penalty: up to -0.20
    """
    reported = action.bugs_found
    n_expected = len(ground_truth_bugs)
    n_reported = len(reported)

    # --- Bug detection ---
    matched_gt_indices = set()
    matched_rep_indices = []

    for ri, rep in enumerate(reported):
        for gi, gt in enumerate(ground_truth_bugs):
            if gi not in matched_gt_indices and _bug_matches_ground_truth(rep, gt):
                matched_gt_indices.add(gi)
                matched_rep_indices.append((ri, gi))
                break

    n_correct = len(matched_gt_indices)
    detection_score = (n_correct / n_expected * 0.40) if n_expected > 0 else 0.0

    # --- Severity accuracy ---
    severity_total = 0.0
    for ri, gi in matched_rep_indices:
        gt_sev = ground_truth_bugs[gi].get("severity", "medium")
        rep_sev = reported[ri].severity
        severity_total += _severity_close(rep_sev, gt_sev)
    severity_score = (severity_total / n_expected * 0.20) if n_expected > 0 else 0.0

    # --- Fix quality ---
    fix_total = 0.0
    for ri, gi in matched_rep_indices:
        gt_bug = ground_truth_bugs[gi]
        gt_fix = gt_bug.get("fix", gt_bug.get("correct_fix", ""))
        gt_desc = gt_bug.get("description", "")
        rep_fix = reported[ri].fix_suggestion.lower()
        rep_desc = reported[ri].description.lower()

        # Combine ground truth fix + description for keyword pool
        combined_gt = (gt_fix + " " + gt_desc).lower()
        fix_keywords = [w for w in combined_gt.split() if len(w) > 4]
        # Also check rep description for fix hints
        combined_rep = rep_fix + " " + rep_desc

        if fix_keywords:
            overlap = sum(1 for kw in fix_keywords if kw in combined_rep)
            score = min(1.0, overlap / max(1, len(fix_keywords) // 3))
            fix_total += score
        else:
            fix_total += 0.6  # partial credit if no reference fix
    fix_score = (fix_total / n_expected * 0.30) if n_expected > 0 else 0.0

    # --- False positive penalty ---
    false_positives = max(0, n_reported - n_correct)
    fp_penalty = min(0.20, false_positives * 0.05)

    total = detection_score + severity_score + fix_score - fp_penalty
    total = max(0.0, min(1.0, total))

    return ReviewRewardInfo(
        bug_detection_score=round(detection_score, 4),
        severity_score=round(severity_score, 4),
        fix_quality_score=round(fix_score, 4),
        false_positive_penalty=round(fp_penalty, 4),
        total_reward=round(total, 4),
        bugs_found=n_reported,
        bugs_expected=n_expected,
        correctly_identified=n_correct,
    )


# ---------------------------------------------------------------------------
# Task-level graders (wrap core grader with task-specific data)
# ---------------------------------------------------------------------------

def grade_easy(action: CodeReviewAction, case: Dict[str, Any]) -> ReviewRewardInfo:
    """Grade an easy (syntax/runtime) review."""
    return grade_review(action, case.get("bugs", []))


def grade_medium(action: CodeReviewAction, case: Dict[str, Any]) -> ReviewRewardInfo:
    """Grade a medium (logic) review."""
    return grade_review(action, case.get("bugs", []))


def grade_hard(action: CodeReviewAction, case: Dict[str, Any]) -> ReviewRewardInfo:
    """Grade a hard (security) review — security bugs weighted heavier."""
    info = grade_review(action, case.get("bugs", []))

    # Bonus: if agent mentioned attack_vector in any description
    attack_keywords = ["attack", "inject", "exploit", "bypass", "execute", "arbitrary"]
    all_descs = " ".join(b.description.lower() for b in action.bugs_found)
    if any(kw in all_descs for kw in attack_keywords):
        bonus = 0.05
        boosted = min(1.0, info.total_reward + bonus)
        info = info.model_copy(update={"total_reward": round(boosted, 4)})

    return info
