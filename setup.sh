#!/usr/bin/env bash
# LearnMate — one-command setup
# Usage: bash setup.sh
set -euo pipefail

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
say() { printf "${GREEN}[LearnMate]${NC} %s\n" "$1"; }
warn() { printf "${YELLOW}[!]${NC} %s\n" "$1"; }
err() { printf "${RED}[ERROR]${NC} %s\n" "$1"; exit 1; }

say "Checking prerequisites..."

# Python
if ! command -v python3 &>/dev/null; then err "python3 not found — install Python >=3.12"; fi
PY=$(python3 -c 'import sys; print(".".join(map(str,sys.version_info[:2])))')
say "  Python: $PY"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)' || err "Python >=3.12 required, got $PY"

# Node.js
if ! command -v node &>/dev/null; then err "node not found — install Node.js >=18"; fi
say "  Node:   $(node -v)"

# npm
if ! command -v npm &>/dev/null; then err "npm not found"; fi
say "  npm:    $(npm -v)"

# uv (install if missing)
if ! command -v uv &>/dev/null; then
    warn "uv not found — installing..."
    curl -LsSf https://astral.sh/uv/install.sh | sh || err "uv install failed"
    export PATH="$HOME/.local/bin:$PATH"
fi
say "  uv:     $(uv --version | head -1)"

# ── Install dependencies ──
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

say ""
say "Installing Node.js dependencies..."
npm install

say "Installing Python dependencies..."
cd python && uv sync && cd ..

# ── Configure ──
if [ ! -f .env ]; then
    cp .env.example .env
    warn ""
    warn "=============================================="
    warn "  .env created from .env.example"
    warn "  Edit .env and fill in your API keys:"
    warn "    ANTHROPIC_API_KEY  (required)"
    warn "    TAVILY_API_KEY     (optional, for search)"
    warn "=============================================="
else
    say ".env already exists — skipping"
fi

say ""
say "Setup complete."
say ""
say "  Start: uv run python start.py"
say "  Tests: cd python && uv run pytest"
say ""
