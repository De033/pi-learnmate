"""
Tavily web search — CLI wrapper for agent use.
Usage: uv run python tavily_search.py "query" [max_results]
Auto-loads TAVILY_API_KEY from .env file.
"""
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from tavily import TavilyClient

# Load .env from project root and python/ directory
_load_paths = [Path(__file__).resolve().parent / ".env",
               Path(__file__).resolve().parent.parent / ".env"]
for _p in _load_paths:
    if _p.exists():
        load_dotenv(_p)

# Fix Windows GBK encoding
sys.stdout.reconfigure(encoding="utf-8")


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: uv run python tavily_search.py <query>"}))
        sys.exit(1)

    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        print(json.dumps({"error": "TAVILY_API_KEY not set"}))
        sys.exit(1)

    query = sys.argv[1]
    max_results = int(sys.argv[2]) if len(sys.argv) > 2 else 5

    client = TavilyClient(api_key=api_key)
    try:
        response = client.search(query, max_results=max_results, search_depth="advanced")
        results = []
        for r in response.get("results", []):
            results.append({
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": (r.get("content","") or "")[:500],
            })
        print(json.dumps({
            "query": query,
            "answer": response.get("answer", ""),
            "results": results,
        }, ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
