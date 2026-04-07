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
    Improved matching: Requires line proximity (±1) AND semantic keyword match.
    """
    gt_type = ground_truth.get("type", "").lower()
    gt_desc = ground_truth.get("description", "").lower()
    
    # 1. Line proximity check (±1 line tolerance)
    if abs(reported.line - ground_truth["line"]) > 1:
        return False

    # 2. Type match (Broadened to catch synonyms)
    rep_type = reported.bug_type.lower()
    type_match = (rep_type == gt_type or gt_type in rep_type or rep_type in gt_type)

    # 3. Description keyword density
    # We now look for meaningful technical terms, including short ones like SQL, XSS, eval.
    rep_desc = reported.description.lower()
    
    # High-value semantic phrases suggested by mentors
    semantic_phrases = [
        "sql injection", "unsanitized input", "user input in query",
        "off-by-one", "infinite loop", "resource leak", "buffer overflow",
        "missing colon", "syntax error", "division by zero", "index out of range"
    ]
    phrase_match = any(p in rep_desc for p in semantic_phrases if p in gt_desc)

    gt_words = [w.strip(".,()\"'") for w in gt_desc.split() if len(w) >= 3]
    important_keywords = [w for w in gt_words if w in BUG_TYPE_KEYWORDS.get(gt_type, []) or len(w) > 5]
    
    match_count = sum(1 for kw in important_keywords if kw in rep_desc)
    # Require at least 2 keywords OR a specific semantic phrase match
    desc_match = phrase_match or (match_count >= min(2, len(important_keywords)))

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
    Smarter grader:
      - Rewards detection (0.40)
      - Rewards severity (0.20)
      - Rewards fix quality (0.30)
      - Aggressive False Positive penalty (unbounded)
    """
    reported = action.bugs_found
    n_expected = len(ground_truth_bugs)
    n_reported = len(reported)

    if n_expected == 0:
        # Decoy case handling: reward if agent reports zero bugs
        if n_reported == 0:
            return ReviewRewardInfo(
                bug_detection_score=0.4, severity_score=0.2, fix_quality_score=0.3,
                false_positive_penalty=0.0, total_reward=0.9, # Bonus for calling out decoy
                bugs_found=0, bugs_expected=0, correctly_identified=0
            )
        else:
            penalty = n_reported * 0.15 # Strong penalty for hallucinating bugs in clean code
            return ReviewRewardInfo(
                bug_detection_score=0.0, severity_score=0.0, fix_quality_score=0.0,
                false_positive_penalty=penalty, total_reward=max(0.0, 0.0 - penalty),
                bugs_found=n_reported, bugs_expected=0, correctly_identified=0
            )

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
        gt_fix = (gt_bug.get("fix") or gt_bug.get("correct_fix") or "").lower()
        rep_fix = reported[ri].fix_suggestion.lower()
        
        # Check if the fix actually looks like code or a specific suggestion
        # Simple heuristic: presence of structural characters
        looks_like_code = any(c in rep_fix for c in "()[]=:")
        gt_keywords = [w for w in gt_fix.split() if len(w) > 3]
        overlap = sum(1 for kw in gt_keywords if kw in rep_fix)
        
        step_score = 0.0
        if overlap >= 1: step_score += 0.5
        if looks_like_code: step_score += 0.5
        fix_total += step_score

    fix_score = (fix_total / n_expected * 0.30) if n_expected > 0 else 0.0

    # --- False positive penalty ---
    # Uncapped penalty for every reported bug that didn't match a ground truth
    false_positives = max(0, n_reported - n_correct)
    fp_penalty = false_positives * 0.15 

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
        matched_gt_indices=list(matched_gt_indices),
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
