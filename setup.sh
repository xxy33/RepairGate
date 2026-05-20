#!/usr/bin/env bash
set -euo pipefail

# RepairGate — first-time bootstrap
# Usage:
#   ./setup.sh            # full setup (recommended)
#   ./setup.sh --minimal  # skip harbor install; analysis scripts only

MINIMAL=false
for arg in "$@"; do
  case "$arg" in
    --minimal) MINIMAL=true ;;
    *)
      echo "Unknown argument: $arg"
      echo "Usage: $0 [--minimal]"
      exit 1
      ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== RepairGate Setup ==="
echo ""

# -----------------------------------------------------------------------
# 1. Detect package manager
# -----------------------------------------------------------------------
USE_UV=false
if command -v uv >/dev/null 2>&1; then
  USE_UV=true
  echo "[ok] uv detected: $(uv --version)"
elif command -v pip >/dev/null 2>&1; then
  echo "[ok] pip detected (uv not found; falling back)"
  echo "     Tip: install uv for a faster, reproducible setup:"
  echo "     https://docs.astral.sh/uv/getting-started/installation/"
else
  echo "[error] Neither uv nor pip found. Install one of:"
  echo "  - uv:  https://docs.astral.sh/uv/getting-started/installation/"
  echo "  - pip: https://pip.pypa.io/en/stable/installation/"
  exit 1
fi

# -----------------------------------------------------------------------
# 2. Require Python 3.10+
# -----------------------------------------------------------------------
PYTHON_BIN="python3"
if command -v python3 >/dev/null 2>&1; then
  PY_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
  PY_MAJOR=$(python3 -c 'import sys; print(sys.version_info.major)')
  PY_MINOR=$(python3 -c 'import sys; print(sys.version_info.minor)')
  if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 10 ]; }; then
    echo "[error] Python 3.10+ required; found $PY_VERSION"
    exit 1
  fi
  echo "[ok] Python $PY_VERSION"
else
  echo "[error] python3 not found in PATH"
  exit 1
fi

# -----------------------------------------------------------------------
# 3. Install project dependencies
# -----------------------------------------------------------------------
echo ""
echo "--- Installing dependencies ---"
cd "$REPO_ROOT"

if [ "$USE_UV" = true ]; then
  uv sync
else
  pip install -e .
fi

# -----------------------------------------------------------------------
# 4. Install harbor (full setup only)
# -----------------------------------------------------------------------
if [ "$MINIMAL" = false ]; then
  echo ""
  echo "--- Installing harbor CLI tool ---"
  if [ "$USE_UV" = true ]; then
    uv tool install 'harbor @ git+https://github.com/laude-institute/harbor.git'
  else
    pip install 'harbor @ git+https://github.com/laude-institute/harbor.git'
  fi
  echo "[ok] harbor installed"
else
  echo ""
  echo "[skip] harbor install skipped (--minimal mode)"
  echo "       Analysis scripts under analysis/ work without harbor."
  echo "       Install it later with:"
  echo "       uv tool install 'harbor @ git+https://github.com/laude-institute/harbor.git'"
fi

# -----------------------------------------------------------------------
# 5. Secrets file
# -----------------------------------------------------------------------
echo ""
echo "--- Secrets ---"
SECRETS_SRC="$REPO_ROOT/configs/secrets.env.example"
SECRETS_DST="$REPO_ROOT/configs/secrets.env"
if [ -f "$SECRETS_DST" ]; then
  echo "[ok] configs/secrets.env already exists — not overwritten"
else
  cp "$SECRETS_SRC" "$SECRETS_DST"
  echo "[created] configs/secrets.env from secrets.env.example"
fi

# -----------------------------------------------------------------------
# 6. test_tasks placeholder
# -----------------------------------------------------------------------
if [ ! -d "$REPO_ROOT/test_tasks" ]; then
  mkdir -p "$REPO_ROOT/test_tasks"
  echo "[created] test_tasks/ directory (currently empty)"
fi

# -----------------------------------------------------------------------
# Done
# -----------------------------------------------------------------------
echo ""
echo "=== Setup complete! ==="
echo ""
echo "Next steps:"
echo ""
echo "  1. Edit configs/secrets.env with your API keys:"
echo "       ANTHROPIC_API_KEY   — required for Claude-class base agent runs"
echo "       OPENAI_API_KEY      — optional, for OpenAI-compatible model runs"
echo "       HF_TOKEN            — required only for SFT / GRPO training phases"
echo ""
echo "  2. Populate test_tasks/ with the SkillFlow benchmark task suite:"
echo "       Follow the SkillFlow project's public data release instructions."
echo "       The expected layout per task family is documented in configs/*.yaml."
echo ""
echo "  3. Run a single iter experiment to verify your setup:"
echo "       source configs/secrets.env"
if [ "$USE_UV" = true ]; then
  echo "       uv run python iterative_shared_skills_runner.py --config configs/iter.yaml"
else
  echo "       python iterative_shared_skills_runner.py --config configs/iter.yaml"
fi
echo ""
echo "  4. See README.md for the full reproduction guide."
echo "     Using Claude Code? CLAUDE.md has all project context."
echo ""
