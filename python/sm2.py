"""
FSRS Spaced Repetition Scheduler — wraps python fsrs package.

Install: pip install fsrs>=6.0.0

Concepts:
  Stability (S)     — how well memory is stored, higher = slower forgetting
  Difficulty (D)    — how hard the material is, affects stability growth
  Retrievability (R) — probability of recall, drops over time since last review
"""

from datetime import datetime

from fsrs import Scheduler, Card, Rating

import store

# ── Rating mapping (user-facing 0-5 → FSRS Rating) ──────────

def _to_rating(quality: int) -> Rating:
    """Map SM-2 style 0-5 quality to FSRS Rating."""
    if quality <= 1:
        return Rating.Again
    elif quality == 2:
        return Rating.Hard
    elif quality == 3:
        return Rating.Good
    else:
        return Rating.Easy


# ── Scheduler ────────────────────────────────────────────────

def create_scheduler(desired_retention: float = 0.9) -> Scheduler:
    """Create an FSRS scheduler with target retention rate."""
    return Scheduler(desired_retention=desired_retention)


def init_card() -> Card:
    """Create a new Card in initial state."""
    return Card()


# ── Core review logic ────────────────────────────────────────

def review_card(card: Card, rating: Rating) -> tuple[Card, dict]:
    """Review a card with the given rating. Returns (updated_card, review_log)."""
    scheduler = create_scheduler()
    new_card, log = scheduler.review_card(card, rating)
    # Compute scheduled_days from card.due
    now = datetime.now(new_card.due.tzinfo) if new_card.due.tzinfo else datetime.now()
    delta = new_card.due - now
    scheduled_days = max(0, int(delta.total_seconds() / 86400))
    return new_card, {
        "rating": log.rating.value,
        "scheduled_days": scheduled_days,
        "elapsed_days": 0,
        "stability": new_card.stability or 0,
        "difficulty": new_card.difficulty or 0,
    }


def process_review(card_id: str, quality: int) -> dict:
    """
    Full review pipeline: load card → review → save → return status.
    Returns: { card_id, new_stage, next_review, message }
    """
    rating = _to_rating(quality)
    state = store.get_fsrs_card(card_id)
    card = Card.from_dict(state["card_json"]) if state else init_card()

    new_card, review_info = review_card(card, rating)
    store.save_fsrs_card(card_id, new_card.to_dict())
    store.log_activity("review", card_id, review_info)

    days = review_info["scheduled_days"]
    if days <= 0: next_review = "今天"
    elif days == 1: next_review = "明天"
    elif days < 7: next_review = f"{days}天后"
    elif days < 30: next_review = f"{days // 7}周后"
    else: next_review = f"{days // 30}月后"

    msgs = {1: "别担心，遗忘是记忆过程的一部分。已重置复习计划。",
            2: "有点生疏，间隔已缩短。下次会更好。",
            3: "不错！间隔已正常延长。",
            4: "掌握得很好！间隔大幅延长。"}

    return {"card_id": card_id, "new_stage": int(review_info["stability"]),
            "next_review": next_review, "message": msgs.get(rating.value, "")}


# ── Due reviews ───────────────────────────────────────────────

def get_due_reviews(limit: int = 10) -> list[dict]:
    """Query due reviews from store, enrich with concept info."""
    rows = store.get_due_reviews(limit)
    return [
        {
            "review_id": r["card_id"],
            "concept": r.get("concept_name", r["card_id"]),
            "sm2_stage": int(r.get("stability", 0)),
            "days_since_last": _days_since(r.get("last_review")),
            "source_question": "",
        }
        for r in rows
    ]


def _days_since(iso_str: str | None) -> int:
    if not iso_str:
        return 0
    try:
        dt = datetime.fromisoformat(iso_str)
        return (datetime.now() - dt).days
    except (ValueError, TypeError):
        return 0
