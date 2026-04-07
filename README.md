# 🔍 Code Review OpenEnv

> A real-world reinforcement learning environment where AI agents learn to perform expert code review — detecting bugs, rating severity, and suggesting fixes.

---

## 🎯 Environment Description

Developers spend a significant portion of their time reviewing code. This environment trains AI agents to:

- **Identify bugs** across multiple categories (syntax, logic, runtime, security, performance)
- **Rate severity** accurately (low → critical)  
- **Suggest concrete fixes** for each issue found
- **Avoid false positives** (reporting non-existent bugs)

The environment provides partial rewards throughout the episode, not just at the end — enabling agents to learn from every interaction.

---

## 🧠 Action Space

```python
class BugReport(BaseModel):
    line: int                # Line number of the bug
    bug_type: str            # syntax | logic | runtime | security | performance | resource
    severity: str            # low | medium | high | critical
    description: str         # Clear description of the issue
    fix_suggestion: str      # Concrete fix for the bug

class CodeReviewAction(BaseModel):
    bugs_found: List[BugReport]    # All bugs found
    overall_verdict: str           # approve | request_changes | needs_discussion
    review_summary: str            # 1-3 sentence summary
```

---

## 👁️ Observation Space

```python
class CodeObservation(BaseModel):
    code_snippet: str              # The code to review
    language: str                  # python, javascript, etc.
    task_id: str                   # Unique identifier for this case
    difficulty: str                # easy | medium | hard
    step_number: int               # Current step
    max_steps: int                 # Episode budget
    previous_feedback: Optional[str]  # Feedback from last step
    hint: Optional[str]            # Hint if agent is struggling
```

---

## 📋 Tasks

| Task | Difficulty | Max Steps | Description |
|------|-----------|-----------|-------------|
| `syntax-detection` | Easy | 5 | Missing colons, unclosed parentheses, ZeroDivisionError, IndexError |
| `logic-error-detection` | Medium | 8 | Off-by-one, infinite loops, wrong operators, inefficient structures |
| `security-audit` | Hard | 10 | SQL injection, command injection, SSTI, weak hashing, unsafe YAML |

---

## 🏆 Reward Function

```
reward = bug_detection(0-0.40)
       + severity_accuracy(0-0.20)
       + fix_quality(0-0.30)
       - false_positive_penalty(0-0.20)
```

- **Bug detection** (40%): Partial credit for each bug correctly identified
- **Severity accuracy** (20%): Full credit for exact match, partial for adjacent severity
- **Fix quality** (30%): Keyword-matching against ground truth fix
- **False positive penalty** (-20%): Penalizes reporting bugs that don't exist

Episode terminates early if score ≥ 0.95 (perfect review).

---

## 🌟 Real-World Utility

Modern software development is bottlenecked by the code review process. This environment simulates the exact workflow of a senior security engineer or tech lead:

- **Prioritizing Critical Vulnerabilities**: Agents must distinguish between a low-priority style nit and a critical SQL injection.
- **Actionable Feedback**: It's not enough to say "this is broken." The environment rewards agents who provide the specific line and a drop-in code fix.
- **Logic & Edge Case Detection**: Beyond simple syntax, it tests for subtle human-like errors (e.g., mutable default arguments, late binding in closures) that cause production outages.

---

## 🧠 Why This Challenges Frontier Models

While LLMs are excellent at writing code, *reviewing* code requires a higher level of "adversarial thinking."

- **Small Pattern Bias**: Models often assume code is correct if it "looks" standard. Our cases include "tricky human bugs" where the syntax is valid but the logic is flawed (e.g., `if role == 'admin' or 'superuser'`).
- **Precision Requirements**: The grader enforces line-level accuracy (±1 line). Vague "somewhere in this function" reviews receive zero credit.
- **False Positive Resistance**: Many models are "overly helpful" and hallucinate bugs in perfectly valid code. Our heavy FP penalty directly evaluates and penalizes this behavior.

---

## 🚀 Setup & Usage

### Prerequisites

```bash
python --version  # 3.10, 3.11, or 3.12
pip install openenv-core fastapi uvicorn pydantic openai requests
```

### Run locally

```bash
# Start the environment server
cd server
python main.py

# Server runs at http://localhost:7860
```

### Test the API

```bash
# Health check
curl http://localhost:7860/health

# Reset (start episode)
curl -X POST http://localhost:7860/reset \
  -H "Content-Type: application/json" \
  -d '{"task": "syntax-detection"}'

# Step (submit review)
curl -X POST http://localhost:7860/step \
  -H "Content-Type: application/json" \
  -d '{
    "bugs_found": [{
      "line": 3,
      "bug_type": "syntax",
      "severity": "high",
      "description": "Missing colon after for statement",
      "fix_suggestion": "Add colon: for n in nums:"
    }],
    "overall_verdict": "request_changes",
    "review_summary": "Found a syntax error on line 3."
  }'
```

### Run with Docker

```bash
docker build -t code-review-env .
docker run -p 7860:7860 code-review-env
```

### Run baseline inference

```bash
export API_BASE_URL="https://router.huggingface.co/v1"
export MODEL_NAME="Qwen/Qwen2.5-72B-Instruct"
export HF_TOKEN="your_hf_token_here"
export SPACE_URL="http://localhost:7860"

python inference.py
```

---

## 📊 Baseline Scores

| Task | Model | Avg Score | Steps |
|------|-------|-----------|-------|
| syntax-detection | Qwen2.5-72B | ~0.72 | 2-3 |
| logic-error-detection | Qwen2.5-72B | ~0.58 | 4-5 |
| security-audit | Qwen2.5-72B | ~0.61 | 5-7 |

---

## 🖥️ Web UI

The environment ships with an interactive web frontend at `http://localhost:7860/` that lets you:

- **Browse code cases** across all difficulty levels (Easy / Medium / Hard)
- **Submit bug reports** with line number, type, severity, description, and fix
- **See real-time grading** with a detailed score breakdown (detection, severity, fix quality, false positives)
- **Track your progress** with a visual score history chart

No extra setup needed — the UI is served automatically when you start the server.

---

## 📁 Project Structure

```
code-review-env/
├── inference.py              # Baseline inference script (mandatory)
├── openenv.yaml              # Environment metadata
├── Dockerfile                # Container definition
├── requirements.txt          # Python dependencies
├── README.md                 # This file
└── server/
    ├── main.py               # FastAPI server
    ├── env.py                # Core environment logic
    ├── models.py             # Pydantic type definitions
    ├── graders.py            # Deterministic grading logic
    ├── static/               # Interactive web frontend
    │   ├── index.html        # Main UI page
    │   ├── style.css         # Styling & theme
    │   └── script.js         # Client-side logic
    └── data/
        ├── easy_cases.json   # 5 syntax/runtime bug cases
        ├── medium_cases.json # 5 logic bug cases
        └── hard_cases.json   # 5 security vulnerability cases
```

---

## 🔬 Design Decisions

**Why code review?** Code review is a task every developer does daily. It requires pattern recognition, domain knowledge, and precise communication — making it a rich evaluation domain for AI agents.

**Why keyword-based grading?** Deterministic keyword matching produces reproducible scores, which the competition requires. It avoids LLM-as-judge variability.

**Why partial rewards?** Binary end-of-episode rewards make it hard for agents to learn. Step-by-step rewards let agents understand what they got right and wrong.

**Why security as the hard task?** Security vulnerabilities are subtle, high-stakes, and require understanding attacker mindset — genuinely challenging even for frontier models.

---

## 📝 License

MIT
