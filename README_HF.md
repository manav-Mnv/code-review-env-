---
title: Code Review OpenEnv
emoji: 🔍
colorFrom: blue
colorTo: green
sdk: docker
pinned: false
tags:
  - openenv
  - reinforcement-learning
  - code-review
  - security
  - python
  - hackathon
  - ai-agents
app_port: 7860
license: mit
---

# 🔍 Code Review OpenEnv

> A real-world OpenEnv environment where AI agents learn to perform expert code review — detecting bugs, rating severity, and suggesting fixes.

## ✨ What is this?

This is an **AI evaluation environment** that tests how well language models can review code. The agent receives Python code snippets and must identify bugs, classify severity, and suggest concrete fixes.

## 🎮 Tasks

| Task | Difficulty | What It Tests |
|------|:----------:|---------------|
| `syntax-detection` | 🟢 Easy | Missing colons, unclosed parens, runtime errors |
| `logic-error-detection` | 🟡 Medium | Off-by-one, infinite loops, wrong operators |
| `security-audit` | 🔴 Hard | SQL injection, command injection, SSTI |

## 🔌 API

```bash
# Start an episode
POST /reset   {"task": "syntax-detection"}

# Submit a review
POST /step    {"env_id": "<id>", "action": {...}}

# Check state
GET /state?env_id=<id>

# Health check
GET /health
```

## 📊 Reward

```
reward = detection(0.40) + severity(0.20) + fix_quality(0.30) - false_positives(0.15/each)
```

## 📖 Full Documentation

See the [GitHub README](https://github.com/manav-Mnv/code-review-env-) for complete documentation, architecture details, and baseline results.

## 👤 Author

**Manav Sinh**
