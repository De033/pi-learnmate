"""
LearnMate launcher — Python API + pi TUI agent.
Usage: uv run python start.py

Environment variables (set in .env file or export):
  ANTHROPIC_API_KEY  — required for pi agent LLM
  TAVILY_API_KEY     — optional, enables web search
  LEARNMATE_PORT     — API port (default 8899)
  LEARNMATE_DATA     — data directory (default ~/.learnmate)
"""
import subprocess
import time
import webbrowser
from pathlib import Path

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")

ROOT = Path(__file__).parent

EXTENSIONS = [
    "extensions/material-browser.ts",
    "extensions/knowledge-card.ts",
    "extensions/review-scheduler.ts",
]


def _pi_cmd() -> str:
    args = " ".join(f'--extension "{e}"' for e in EXTENSIONS)
    return f"npx pi {args}"


def main():
    print("LearnMate starting...")
    print()

    # Start Python API
    api = subprocess.Popen(
        ["uv", "run", "python", "server.py"],
        cwd=ROOT / "python",
        shell=True,
    )
    time.sleep(3)
    print("  [1/2] Python API → http://127.0.0.1:8899")

    # Start pi agent TUI in new terminal
    subprocess.Popen(
        f'start "LearnMate Agent" cmd /c "{_pi_cmd()}"',
        cwd=ROOT,
        shell=True,
    )
    time.sleep(1)
    print("  [2/2] pi Agent  → new terminal window")

    print()
    print("  Web Reader: http://127.0.0.1:8899/static/card.html")
    print("  Web Review: http://127.0.0.1:8899/static/review.html")
    print()

    webbrowser.open("http://127.0.0.1:8899/static/card.html")

    print("Press Ctrl+C to stop API. Close the pi terminal manually.")

    try:
        api.wait()
    except KeyboardInterrupt:
        print("\nShutting down...")
        api.terminate()
        api.wait()
        print("Done.")


if __name__ == "__main__":
    main()
