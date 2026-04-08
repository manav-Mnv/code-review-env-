<![CDATA[<div align="center">

# 🔍 Code Review OpenEnv

### _An AI Benchmark for Training Agents to Perform Expert Code Review_

[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://docker.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)
[![HuggingFace Space](https://img.shields.io/badge/🤗%20HuggingFace-Space-orange?style=for-the-badge)](https://huggingface.co/spaces/)
[![OpenEnv](https://img.shields.io/badge/OpenEnv-Compatible-green?style=for-the-badge)]()

<br/>

> **A real-world reinforcement learning environment where AI agents learn to detect bugs, rate severity, and suggest fixes — just like a senior engineer.**

<br/>

[Getting Started](#-quick-start) · [How It Works](#-how-it-works) · [API Reference](#-api-reference) · [Baseline Results](#-baseline-results) · [Contributing](#-contributing)

---

</div>

## 📌 Problem Statement

Developers spend **~30% of their engineering time** reviewing code. Despite advances in AI-assisted coding, no benchmark existed to measure how well AI agents can *review* code — a task that demands adversarial thinking, domain expertise, and precise communication.

**Code Review OpenEnv** fills this gap by providing a structured, graded, and reproducible environment where agents must:

| Capability | Description |
|---|---|
| 🐛 **Bug Detection** | Identify bugs across 6 categories: syntax, logic, runtime, security, performance, resource |
| ⚠️ **Severity Rating** | Classify each bug as `low` · `medium` · `high` · `critical` |
| 🔧 **Fix Suggestion** | Provide concrete, drop-in code fixes for every issue found |
| 🚫 **False Positive Resistance** | Avoid hallucinating bugs in clean, correct code |

---

## 🧠 Why This Is Hard

While LLMs excel at *writing* code, **reviewing** code is a fundamentally different skill:

- **🔍 Small Pattern Bias** — Models assume code is correct if it "looks" standard. Our dataset contains valid-looking code with subtle human bugs (e.g., `if role == 'admin' or 'superuser'` always returns `True`).
- **🎯 Precision Requirements** — The grader enforces **line-level accuracy (±1 line)**. Vague "somewhere in this function" reviews get zero credit.
- **🤖 Over-helpfulness Trap** — Many models hallucinate bugs in perfectly valid code. Our **aggressive false positive penalty** directly evaluates this.
- **🔒 Security Reasoning** — Hard-mode tasks test for SQL injection, SSTI, and command injection — requiring an attacker's mindset, not just a programmer's.

---

## ✨ Key Features

<table>
<tr>
<td width="50%">

### 🎮 Interactive Web UI
A built-in glassmorphism-styled web interface to browse code cases, submit bug reports, and see real-time grading — no extra setup needed.

### 📊 Transparent Scoring
Every score is broken down into detection, severity, fix quality, and false positive components — full visibility into agent performance.

</td>
<td width="50%">

### 🔄 Step-by-Step Rewards  
Partial rewards at every step, not just end-of-episode — enabling faster RL training and better learning signals.

### 🏗️ OpenEnv Compatible
Fully compliant with the [OpenEnv specification](https://huggingface.co/openenv) — `reset()` / `step()` / `state()` interface with Docker deployment.

</td>
</tr>
</table>

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                        Code Review OpenEnv                       │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────┐     ┌───────────┐     ┌───────────┐               │
│  │  Agent /  │────▶│  FastAPI   │────▶│  Env Core │               │
│  │  LLM     │◀────│  Server    │◀────│  (env.py) │               │
│  └──────────┘     └───────────┘     └─────┬─────┘               │
│       │                │                   │                     │
│       │           ┌────┴────┐        ┌─────┴─────┐              │
│       │           │ Web UI  │        │  Graders  │              │
│       │           │(static/)│        │(graders.py)│              │
│       │           └─────────┘        └─────┬─────┘              │
│       │                                    │                     │
│       │                              ┌─────┴─────┐              │
│       │                              │   Data    │              │
│       │                              │  (JSON)   │              │
│       │                              └───────────┘              │
│       │                                                          │
│  ┌────┴─────────────────────────────────────────────────────┐   │
│  │                    Reward Pipeline                        │   │
│  │  Detection(0.40) + Severity(0.20) + Fix(0.30) - FP(0.20)│   │
│  └──────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+ (recommended: 3.11)
- pip

### 1️⃣ Clone & Install

```bash
git clone https://github.com/<your-username>/code-review-env.git
cd code-review-env
pip install -r requirements.txt
```

### 2️⃣ Run the Server

```bash
cd server
python main.py
```

The server starts at **http://localhost:7860** with:
- 🌐 Interactive Web UI at `/`
- 🔌 REST API at `/reset`, `/step`, `/state`, `/health`
- 📋 Task listing at `/tasks`

### 3️⃣ Run Tests

```bash
python test_local.py
```

### 4️⃣ Docker (Optional)

```bash
docker build -t code-review-env .
docker run -p 7860:7860 code-review-env
```

---

## 📋 Tasks

The environment ships with **3 progressive difficulty tiers** and **15+ curated code cases** including decoy (clean code) cases:

| Task | Difficulty | Max Steps | Cases | What It Tests |
|------|:----------:|:---------:|:-----:|---------------|
| `syntax-detection` | 🟢 Easy | 5 | 16 | Missing colons, unclosed parens, typos, `IndexError`, `ZeroDivisionError` |
| `logic-error-detection` | 🟡 Medium | 8 | 5 | Off-by-one errors, infinite loops, mutable defaults, wrong operators |
| `security-audit` | 🔴 Hard | 10 | 5 | SQL injection, command injection, SSTI, weak hashing, unsafe YAML |

### Decoy Cases

Some cases contain **zero bugs** — testing whether the agent can correctly identify clean code without hallucinating issues.

---

## 🔌 API Reference

### `POST /reset`

Start a new episode.

```bash
curl -X POST http://localhost:7860/reset \
  -H "Content-Type: application/json" \
  -d '{"task": "syntax-detection"}'
```

**Response:**
```json
{
  "env_id": "550e8400-e29b-41d4-a716-446655440000",
  "observation": {
    "code_snippet": "def calculate_average(nums):\n    total = 0\n    for n in nums\n        total += n\n    return total / len(nums)",
    "language": "python",
    "task_id": "easy_001",
    "difficulty": "easy",
    "step_number": 0,
    "max_steps": 5,
    "previous_feedback": null,
    "hint": null
  },
  "info": {"task": "syntax-detection", "case_id": "easy_001"}
}
```

### `POST /step`

Submit a code review action.

```bash
curl -X POST http://localhost:7860/step \
  -H "Content-Type: application/json" \
  -d '{
    "env_id": "<your-env-id>",
    "action": {
      "bugs_found": [{
        "line": 3,
        "bug_type": "syntax",
        "severity": "high",
        "description": "Missing colon after for statement",
        "fix_suggestion": "Add colon: for n in nums:"
      }],
      "overall_verdict": "request_changes",
      "review_summary": "Found a syntax error on line 3."
    }
  }'
```

**Response:**
```json
{
  "observation": { "..." },
  "reward": 0.72,
  "done": false,
  "info": {
    "reward_breakdown": {
      "bug_detection_score": 0.20,
      "severity_score": 0.10,
      "fix_quality_score": 0.15,
      "false_positive_penalty": 0.0,
      "total_reward": 0.45,
      "bugs_found": 1,
      "bugs_expected": 2,
      "correctly_identified": 1
    }
  }
}
```

### `GET /state?env_id=<uuid>`

Inspect current environment state.

### `GET /health`

Health check endpoint.

```json
{"status": "ok", "env": "code-review-env", "version": "1.0.0"}
```

### `GET /tasks`

List all available tasks with difficulty and step limits.

---

## 🧪 Action & Observation Schemas

### Action Space

```python
class BugReport(BaseModel):
    line: int                # Line number of the bug (±1 tolerance)
    bug_type: str            # syntax | logic | runtime | security | performance | resource
    severity: str            # low | medium | high | critical
    description: str         # Clear technical description
    fix_suggestion: str      # Concrete drop-in code fix

class CodeReviewAction(BaseModel):
    bugs_found: List[BugReport]    # All bugs identified
    overall_verdict: str           # approve | request_changes | needs_discussion
    review_summary: str            # 1-3 sentence summary
```

### Observation Space

```python
class CodeObservation(BaseModel):
    code_snippet: str              # The code under review
    language: str                  # Programming language
    task_id: str                   # Unique case identifier
    difficulty: str                # easy | medium | hard
    step_number: int               # Current step in episode
    max_steps: int                 # Episode budget
    previous_feedback: Optional[str]  # Grading feedback from last step
    hint: Optional[str]            # Hint if agent is struggling
```

---

## 🏆 Reward Function

The reward function is **deterministic and fully transparent** — no LLM-as-judge variability:

```
reward = detection(0.40) + severity(0.20) + fix_quality(0.30) - false_positives(0.15/each)
```

| Component | Weight | How It Works |
|-----------|:------:|-------------|
| **Bug Detection** | 40% | Partial credit for each correctly located bug (line ±1 + keyword match) |
| **Severity Accuracy** | 20% | `1.0` for exact match, `0.5` for adjacent severity, `0.0` for far off |
| **Fix Quality** | 30% | Keyword overlap with ground truth fix + structural code indicators |
| **False Positive Penalty** | -15% each | Per-bug penalty for reporting non-existent bugs. Heavy cost for hallucination |

### Special Mechanics

- **🏁 Early termination:** Episode ends if score ≥ 0.95 (perfect review)
- **💡 Adaptive hints:** If the agent scores < 0.4 after N steps, a non-spoiling hint is shown
- **📈 Incremental discovery:** Bonus reward for finding *new* bugs not reported in previous steps
- **⏱️ Step cost:** Small -0.02 penalty per step to encourage efficiency
- **🔒 Security bonus:** +0.05 for mentioning attack vectors in hard-mode security tasks

---

## 📊 Baseline Results

Baseline performance using **Qwen2.5-72B-Instruct** via the HuggingFace Inference API:

| Task | Avg Score | Avg Steps | Success Rate |
|------|:---------:|:---------:|:------------:|
| `syntax-detection` | ~0.72 | 2-3 | ✅ |
| `logic-error-detection` | ~0.58 | 4-5 | ✅ |
| `security-audit` | ~0.61 | 5-7 | ✅ |

### Run the Baseline

```bash
export API_BASE_URL="https://router.huggingface.co/v1"
export MODEL_NAME="Qwen/Qwen2.5-72B-Instruct"
export HF_TOKEN="your_hf_token_here"
export SPACE_URL="http://localhost:7860"

python inference.py
```

**Expected output format:**
```
[START] task=syntax-detection env=code-review-env model=Qwen/Qwen2.5-72B-Instruct
[STEP]  step=1 action='{...}' reward=0.72 done=false error=null
[END]   success=true steps=2 score=0.680 rewards=0.72,0.64
```

---

## 🖥️ Web UI

The environment ships with an elegant interactive frontend — no extra setup needed:

- **Browse** code cases across Easy / Medium / Hard tiers
- **Submit** bug reports with line number, type, severity, description, and fix
- **View** real-time grading with a detailed score breakdown
- **Run AI** evaluation directly from the browser (requires `HF_TOKEN` env variable)

> Access the UI at `http://localhost:7860/` after starting the server.

---

## 📁 Project Structure

```
code-review-env/
│
├── 📄 README.md                 # You are here
├── 📄 openenv.yaml              # OpenEnv environment metadata
├── 📄 inference.py              # Baseline inference script (competition mandatory)
├── 📄 test_local.py             # Comprehensive test suite (7 test categories)
├── 📄 Dockerfile                # Production container definition
├── 📄 requirements.txt          # Python dependencies
├── 📄 setup.sh                  # One-command local setup
├── 📄 deploy.sh                 # HuggingFace Spaces deployment script
├── 📄 README_HF.md              # HuggingFace Space metadata card
│
└── server/
    ├── 📄 main.py               # FastAPI server — routes, session mgmt, CORS
    ├── 📄 env.py                # Core environment logic — reset/step/state
    ├── 📄 models.py             # Pydantic schemas — actions, observations, rewards
    ├── 📄 graders.py            # Deterministic grading engine — keyword matching
    │
    ├── static/                  # Interactive web frontend
    │   ├── 📄 index.html        # Dashboard layout
    │   ├── 📄 style.css         # Glassmorphism theme & responsive design
    │   └── 📄 script.js         # Client-side API integration
    │
    └── data/
        ├── 📄 easy_cases.json   # 16 syntax/runtime bug cases (incl. decoys)
        ├── 📄 medium_cases.json # 5 logic bug cases
        └── 📄 hard_cases.json   # 5 security vulnerability cases
```

---

## ☁️ Deploy to HuggingFace Spaces

```bash
# Prerequisites
pip install huggingface_hub
huggingface-cli login

# Deploy
./deploy.sh <your-hf-username>
```

This will:
1. Create a Docker-based HuggingFace Space
2. Push all project files
3. Auto-build and serve at `https://<username>-code-review-env.hf.space`

---

## 🔬 Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Why code review?** | Every developer reviews code daily. It requires pattern recognition, domain knowledge, and precise communication — a rich evaluation domain for AI. |
| **Why keyword-based grading?** | Deterministic grading = reproducible scores. No LLM-as-judge variability. Required by the competition spec. |
| **Why partial (step-by-step) rewards?** | Binary end-of-episode rewards provide no learning signal. Per-step rewards tell the agent *what* it got right and wrong. |
| **Why security as the hard tier?** | Security vulnerabilities are subtle, high-stakes, and require adversarial thinking — genuinely challenging even for frontier models. |
| **Why include decoy cases?** | Tests false positive resistance. Many models hallucinate bugs in clean code. Our penalty directly measures this. |
| **Why session-based `env_id`?** | Enables multiple concurrent evaluators without state collision. Essential for benchmarking at scale. |

---

## 🧪 Testing

The test suite (`test_local.py`) validates **7 categories** before submission:

```
1. Environment Instantiation     — All 3 tasks create successfully
2. Observation Validity          — reset() returns well-formed observations
3. Reward Range                  — Rewards always in [0.0, 1.0]
4. State Validity                — state() returns correct lifecycle info
5. Episode Termination           — done flag fires at max_steps
6. Grader Determinism            — Same input → same reward (always)
7. End-to-End All Tasks          — Good agent scores ≥ 0.5 on every task
```

Run it:
```bash
python test_local.py
```

Expected output:
```
🎉 ALL TESTS PASSED — Ready to submit!
```

---

## 🤝 Contributing

Contributions are welcome! Here's how:

1. **Fork** the repository
2. **Create** a feature branch (`git checkout -b feat/new-cases`)
3. **Add** your changes (new test cases, grader improvements, UI enhancements)
4. **Test** everything (`python test_local.py`)
5. **Submit** a Pull Request

### Adding New Code Cases

Add entries to `server/data/{easy,medium,hard}_cases.json`:

```json
{
  "id": "easy_017",
  "code": "def example():\n    ...",
  "language": "python",
  "bugs": [
    {
      "line": 2,
      "type": "syntax",
      "description": "Description of the bug",
      "severity": "high"
    }
  ],
  "correct_fixes": ["How to fix it"]
}
```

---

## 👤 Author

**Manav Sinh**

---

## 📝 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<div align="center">

**Built with ❤️ for the OpenEnv Hackathon**

_If this environment taught your AI to review code better, give it a ⭐_

</div>
]]>
