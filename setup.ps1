# LearnMate — one-command setup (Windows PowerShell)
# Usage: .\setup.ps1

$ErrorActionPreference = "Stop"
$ROOT = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ROOT

function Say { Write-Host "[LearnMate] $args" -ForegroundColor Green }
function Warn { Write-Host "[!] $args" -ForegroundColor Yellow }
function Die { Write-Host "[ERROR] $args" -ForegroundColor Red; exit 1 }

Say "Checking prerequisites..."

# Python
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command python3 -ErrorAction SilentlyContinue }
if (-not $py) { Die "Python not found — install Python >=3.12 from https://python.org" }
$pyVer = & $py.Source -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
Say "  Python: $pyVer"
$verCheck = & $py.Source -c "import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)"
if ($LASTEXITCODE -ne 0) { Die "Python >=3.12 required, got $pyVer" }

# Node.js
$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) { Die "Node.js not found — install from https://nodejs.org" }
Say "  Node:   $(node -v)"

# npm
$npm = Get-Command npm -ErrorAction SilentlyContinue
if (-not $npm) { Die "npm not found" }
Say "  npm:    $(npm -v)"

# uv
$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) {
    Warn "uv not found — installing..."
    irm https://astral.sh/uv/install.ps1 | iex
    $env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"
}
Say "  uv:     $(uv --version | Select-Object -First 1)"

# ── Install dependencies ──
Say ""
Say "Installing Node.js dependencies..."
npm install

Say "Installing Python dependencies..."
Set-Location python; uv sync; Set-Location ..

# ── Configure ──
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Warn ""
    Warn "=============================================="
    Warn "  .env created from .env.example"
    Warn "  Edit .env and fill in your API keys:"
    Warn "    ANTHROPIC_API_KEY  (required)"
    Warn "    TAVILY_API_KEY     (optional, for search)"
    Warn "=============================================="
} else {
    Say ".env already exists — skipping"
}

Say ""
Say "Setup complete."
Say ""
Say "  Start: uv run python start.py"
Say "  Tests: cd python; uv run pytest"
Say ""
