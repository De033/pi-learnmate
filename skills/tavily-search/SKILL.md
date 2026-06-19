# Tavily Web Search

Use this skill when you need to search the web for facts, references, or external information.

## How to use
```bash
cd pi_learnmate/python && uv run python tavily_search.py "your query" 5
```
The TAVILY_API_KEY environment variable must be set.

## Output
JSON with structure:
```json
{
  "query": "search query",
  "answer": "AI-generated summary",
  "results": [
    {"title": "...", "url": "...", "content": "snippet..."}
  ]
}
```

## When to use
- Facts and references beyond the local wiki
- Current information not in the knowledge base
- External validation of concepts
- Research for article generation
