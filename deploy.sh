#!/usr/bin/env bash
# deploy.sh — Deploy code-review-env to HuggingFace Spaces
#
# Usage:
#   ./deploy.sh <hf-username>
#
# Prerequisites:
#   pip install huggingface_hub
#   huggingface-cli login
#
# Example:
#   ./deploy.sh manav-sinh

set -euo pipefail

USERNAME="${1:-}"
if [ -z "$USERNAME" ]; then
    echo "Usage: ./deploy.sh <hf-username>"
    exit 1
fi

REPO_NAME="code-review-env"
SPACE_ID="${USERNAME}/${REPO_NAME}"

echo "================================================"
echo "  Deploying to HuggingFace Space: $SPACE_ID"
echo "================================================"

# Step 1: Create the HF Space (Docker SDK)
echo ""
echo "[1/4] Creating HF Space..."
python3 -c "
from huggingface_hub import HfApi
api = HfApi()
try:
    api.create_repo(
        repo_id='${SPACE_ID}',
        repo_type='space',
        space_sdk='docker',
        exist_ok=True,
        private=False,
    )
    print('  Space created/exists: https://huggingface.co/spaces/${SPACE_ID}')
except Exception as e:
    print(f'  Note: {e}')
"

# Step 2: Clone / init git
echo ""
echo "[2/4] Setting up git..."
CLONE_DIR="/tmp/${REPO_NAME}-deploy"
rm -rf "$CLONE_DIR"
git clone "https://huggingface.co/spaces/${SPACE_ID}" "$CLONE_DIR" 2>/dev/null || {
    mkdir -p "$CLONE_DIR"
    cd "$CLONE_DIR"
    git init
    git remote add origin "https://huggingface.co/spaces/${SPACE_ID}"
    cd -
}

# Step 3: Copy project files
echo ""
echo "[3/4] Copying files..."
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Copy all files except cache and git
rsync -av --exclude='__pycache__' --exclude='.git' --exclude='*.pyc' \
    "$SCRIPT_DIR/" "$CLONE_DIR/"

# Use the HF-specific README
cp "$SCRIPT_DIR/README_HF.md" "$CLONE_DIR/README.md"

# Step 4: Push to HF
echo ""
echo "[4/4] Pushing to HuggingFace..."
cd "$CLONE_DIR"
git add -A
git commit -m "Deploy code-review-env v1.0.0" || echo "Nothing to commit"
git push origin main 2>/dev/null || git push origin master 2>/dev/null || {
    git push --set-upstream origin main
}

echo ""
echo "================================================"
echo "  ✅ Deployed!"
echo "  Space URL: https://huggingface.co/spaces/${SPACE_ID}"
echo "  API URL:   https://${USERNAME}-${REPO_NAME}.hf.space"
echo ""
echo "  Next: Set environment variables in HF Space settings:"
echo "    HF_TOKEN=<your-token>"
echo "    API_BASE_URL=https://router.huggingface.co/v1"
echo "    MODEL_NAME=Qwen/Qwen2.5-72B-Instruct"
echo "    SPACE_URL=https://${USERNAME}-${REPO_NAME}.hf.space"
echo "================================================"
