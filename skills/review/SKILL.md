# Review

FSRS spaced-repetition review session.

## When
"复习", "今天要复习什么", "review"

## Flow
1. Call `check_reviews` → list due items
2. For each: ask recall question → student answers → rate 0-5 → call `review_item`
3. Summarize: done count, next review date

## Rating
| Score | Meaning | Effect |
|-------|---------|--------|
| 0 | Complete blackout | Reset |
| 1-2 | Significant forgetting | Shorten interval |
| 3 | Correct with effort | Normal interval |
| 4-5 | Fluent recall | Extend interval |

## Tips
- Under 30s per item — keep it lightweight
- Review page: `http://127.0.0.1:8899/static/review.html` also works
- If student struggles, suggest re-reading the article, then retry
