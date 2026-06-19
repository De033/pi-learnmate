# Progress

## Status
In Progress (v0.2.0)

## Completed

- Knowledge search subagent (`knowledge-search.md`) — 4-pass search: wiki → web → materials → cards
- Article generation subagent (`article-generator.md`) — HTML learning materials + wiki summary
- Flashcard generation subagent (`card-generator.md`) — 3-5 FSRS cards per concept
- TypeScript extensions: `browse_materials`, `open_card`, `check_reviews`, `review_item`
- Python backend: FastAPI server (10 endpoints), SQLite store (6 tables), FSRS scheduler (py-fsrs v6+)
- Tavily web search CLI integration
- Web frontend: `card.html` (reading), `review.html` (spaced repetition), `index.html`, `style.css`
- 24 unit tests covering sm2.py and store.py
- Architecture documentation (`ARCHITECTURE.md`)

## In Progress

- Dashboard frontend page (`dashboard.html`) — API endpoint exists
- Integration testing of full learning loop

## Last Updated
2026-06-18
