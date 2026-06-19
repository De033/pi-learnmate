import store

class TestMaterials:
    def test_save_and_read(self):
        store.save_material("test.html", "<h1>Hello</h1>")
        html = store.read_material_html("test.html")
        assert html == "<h1>Hello</h1>"

    def test_list(self):
        store.save_material("a.html", "<h1>A</h1>")
        store.save_material("b.html", "<h1>B</h1>")
        items = store.list_materials()
        assert len(items) >= 2

    def test_count(self):
        store.save_material("count.html", "<h1>C</h1>")
        assert store.count_materials() >= 1

class TestFSRSState:
    def test_save_and_get(self):
        store.save_fsrs_card("card-1", {"due": "2026-06-01", "stability": 7.0, "difficulty": 0.5})
        saved = store.get_fsrs_card("card-1")
        assert saved is not None
        assert saved["stability"] == 7.0

    def test_update(self):
        store.save_fsrs_card("card-2", {"due": "2026-06-01", "stability": 3.0, "difficulty": 0.5})
        store.save_fsrs_card("card-2", {"due": "2026-06-15", "stability": 10.0, "difficulty": 0.3})
        saved = store.get_fsrs_card("card-2")
        assert saved["stability"] == 10.0

    def test_due_reviews(self):
        store.save_fsrs_card("due-card", {"due": "2020-01-01", "stability": 1.0, "difficulty": 0.5})
        due = store.get_due_reviews()
        assert len(due) >= 1

class TestQuizSessions:
    def test_session(self):
        sid = store.create_quiz_session("c1", [], "easy")
        s = store.get_quiz_session(sid)
        assert s is not None
        assert s["difficulty"] == "easy"

    def test_complete(self):
        sid = store.create_quiz_session("c2", [], "medium")
        store.complete_quiz_session(sid, 3, 2, True)
        s = store.get_quiz_session(sid)
        assert s["total"] == 3

class TestCards:
    def test_create_and_list(self):
        cid = store.create_card("bayes", "Q?", "A!", "art-1", "block-1")
        card = store.get_card(cid)
        assert card is not None
        assert card["question"] == "Q?"
        cards = store.list_cards()
        assert len(cards) >= 1

class TestActivityLog:
    def test_log(self):
        store.log_activity("test", "c1", {"k": "v"})
        stats = store.get_stats()
        assert isinstance(stats["total_cards"], int)

    def test_weekly(self):
        store.log_activity("quiz", "c1")
        assert isinstance(store.get_weekly_activity(), list)

class TestSettings:
    def test_set_get(self):
        store.set_setting("theme", "dark")
        assert store.get_setting("theme") == "dark"

    def test_get_default(self):
        assert store.get_setting("nonexistent") == ""

    def test_get_with_default(self):
        assert store.get_setting("missing", "fallback") == "fallback"


class TestEdgeCases:
    def test_read_material_missing(self):
        assert store.read_material_html("nonexistent.html") is None

    def test_get_fsrs_card_missing(self):
        assert store.get_fsrs_card("no-such-card") is None

    def test_get_card_missing(self):
        assert store.get_card("no-such-card") is None

    def test_get_task_missing(self):
        assert store.get_task("no-such-task") is None

    def test_count_cards(self):
        before = store.count_cards()
        store.create_card("test", "Q", "A")
        assert store.count_cards() == before + 1

    def test_get_quiz_history(self):
        sid = store.create_quiz_session("hist-test", [{"q": "test"}], "easy")
        store.complete_quiz_session(sid, 5, 4, True)
        history = store.get_quiz_history("hist-test")
        assert len(history) >= 1
        assert "score" in history[0]

    def test_get_stats(self):
        stats = store.get_stats()
        assert "total_cards" in stats
        assert "due_reviews" in stats
        assert "total_materials" in stats
