from fsrs import Card, Rating
import sm2

class TestFSRS:
    def test_init_card(self):
        assert isinstance(sm2.init_card(), Card)

    def test_review_good(self):
        card = sm2.init_card()
        new_card, log = sm2.review_card(card, Rating.Good)
        assert log["stability"] > 0

    def test_review_again(self):
        card = sm2.init_card()
        new_card, log = sm2.review_card(card, Rating.Again)
        assert new_card is not None

    def test_card_serialization(self):
        d = sm2.init_card().to_dict()
        assert Card.from_dict(d) is not None

class TestProcessReview:
    def test_process_review(self):
        import store
        result = sm2.process_review("test-card-1", 3)
        assert result["card_id"] == "test-card-1"
        assert result["new_stage"] > 0

    def test_process_review_again(self):
        import store
        result = sm2.process_review("test-card-2", 0)
        assert "message" in result

    def test_due_reviews(self):
        assert isinstance(sm2.get_due_reviews(5), list)

class TestRating:
    def test_mapping(self):
        assert sm2._to_rating(0) == Rating.Again
        assert sm2._to_rating(1) == Rating.Again
        assert sm2._to_rating(2) == Rating.Hard
        assert sm2._to_rating(3) == Rating.Good
        assert sm2._to_rating(4) == Rating.Easy
        assert sm2._to_rating(5) == Rating.Easy


class TestDaysSince:
    def test_none(self):
        assert sm2._days_since(None) == 0

    def test_invalid(self):
        assert sm2._days_since("not-a-date") == 0

    def test_empty(self):
        assert sm2._days_since("") == 0

    def test_valid(self):
        from datetime import datetime, timedelta
        past = (datetime.now() - timedelta(days=3)).isoformat()
        assert sm2._days_since(past) >= 3


class TestCreateScheduler:
    def test_default(self):
        s = sm2.create_scheduler()
        assert s is not None

    def test_custom_retention(self):
        s = sm2.create_scheduler(desired_retention=0.8)
        assert s is not None
