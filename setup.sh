#!/usr/bin/env bash
# setup.sh — Local development setup
#
# Usage: ./setup.sh

set -euo pipefail

echo "================================================"
echo "  Code Review OpenEnv — Local Setup"
echo "================================================"

# Check Python version
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python: $PYTHON_VERSION"

# Install dependencies
echo ""
echo "[1/3] Installing dependencies..."
pip install -r requirements.txt -q
echo "  Done."

# Run tests
echo ""
echo "[2/3] Running test suite..."
python3 test_local.py

# Start server
echo ""
echo "[3/3] Starting server on http://localhost:7860 ..."
echo "  Press Ctrl+C to stop."
echo ""
cd server && PYTHONPATH=. python main.py
