"""API endpoint tests — uses FastAPI TestClient with isolated DB."""
import pytest
from fastapi.testclient import TestClient

# Isolate before importing server (it calls store/sm2 on import)
import os
import tempfile


@pytest.fixture(autouse=True)
def isolate():
    tmpdir = tempfile.mkdtemp()
    os.environ["LEARNMATE_DATA"] = tmpdir
    import store
    if store._conn is not None:
        try:
            store._conn.close()
        except Exception:
            pass
    store._conn = None
    yield
    if store._conn is not None:
        try:
            store._conn.close()
        except Exception:
            pass
    store._conn = None


@pytest.fixture
def client():
    from server import app
    return TestClient(app)


class TestMaterialsAPI:
    def test_list_empty(self, client):
        resp = client.get("/materials")
        assert resp.status_code == 200
        data = resp.json()
        assert "total" in data
        assert "items" in data

    def test_list_with_items(self, client):
        import store
        store.save_material("test.html", "<h1>Test</h1>")
        resp = client.get("/materials")
        data = resp.json()
        assert data["total"] >= 1
        assert data["items"][0]["filename"] == "test.html"

    def test_get_card_html(self, client):
        import store
        store.save_material("test.html", "<h1>Hello World</h1>")
        resp = client.get("/card/test.html")
        assert resp.status_code == 200
        assert "Hello World" in resp.text

    def test_get_card_not_found(self, client):
        resp = client.get("/card/nonexistent.html")
        assert resp.status_code == 404


class TestCardsAPI:
    def test_create_card(self, client):
        resp = client.post("/cards", json={
            "concept_id": "bayes",
            "question": "P(A|B)是什么",
            "answer": "条件概率",
            "source_article_id": "bayes.html",
            "source_block": "定义",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "created"
        assert "id" in data

    def test_list_cards(self, client):
        client.post("/cards", json={"concept_id": "test", "question": "Q", "answer": "A"})
        resp = client.get("/cards")
        assert resp.status_code == 200
        assert resp.json()["total"] >= 1

    def test_list_cards_by_concept(self, client):
        client.post("/cards", json={"concept_id": "math", "question": "Q1", "answer": "A1"})
        client.post("/cards", json={"concept_id": "phys", "question": "Q2", "answer": "A2"})
        resp = client.get("/cards?concept_id=math")
        data = resp.json()
        for item in data["items"]:
            assert item["concept_id"] == "math"


class TestReviewAPI:
    def test_due_reviews(self, client):
        resp = client.get("/review/due")
        assert resp.status_code == 200
        assert "due_count" in resp.json()

    def test_submit_invalid_quality(self, client):
        resp = client.post("/review/submit", json={"review_id": "x", "quality": 99})
        assert resp.status_code == 422, f"expected 422, got {resp.status_code}"


class TestTasksAPI:
    def test_create_and_list(self, client):
        resp = client.post("/tasks", json={"type": "generate", "concept_id": "test"})
        assert resp.status_code == 200
        tid = resp.json()["id"]

        pending = client.get("/tasks/pending")
        assert pending.status_code == 200
        assert len(pending.json()["tasks"]) >= 1

    def test_update_task(self, client):
        resp = client.post("/tasks", json={"type": "test", "concept_id": "x"})
        tid = resp.json()["id"]
        resp2 = client.put(f"/tasks/{tid}?status=done&result=ok")
        assert resp2.status_code == 200
        assert resp2.json()["status"] == "done"


class TestDashboardAPI:
    def test_dashboard_empty(self, client):
        resp = client.get("/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_cards" in data
        assert "total_materials" in data
        assert "due_reviews" in data


class TestEdgeCases:
    def test_create_card_minimal(self, client):
        """Card with only required fields."""
        resp = client.post("/cards", json={"concept_id": "x", "question": "?", "answer": "!"})
        assert resp.status_code == 200

    def test_material_special_chars(self):
        import store
        store.save_material("test-file_v2.html", "<p>content</p>")
        items = store.list_materials()
        filenames = [m["filename"] for m in items]
        assert "test-file_v2.html" in filenames

    def test_create_task_full_payload(self, client):
        resp = client.post("/tasks", json={
            "type": "quiz",
            "concept_id": "bayes",
            "payload": {"questions": [{"q": "test", "a": "ans"}]},
        })
        assert resp.status_code == 200


class TestCardMeta:
    def test_meta_ok(self, client):
        import store
        store.save_material("test-meta.html", "<h1>Meta Test</h1>")
        resp = client.get("/card/test-meta.html/meta")
        assert resp.status_code == 200
        data = resp.json()
        assert data["filename"] == "test-meta.html"
        assert "url" in data

    def test_meta_not_found(self, client):
        resp = client.get("/card/nonexistent.html/meta")
        assert resp.status_code == 404

    def test_meta_bad_filename(self, client):
        # non-.html extension rejected by _safe_filename
        resp = client.get("/card/test.txt/meta")
        assert resp.status_code == 400


class TestValidation:
    def test_card_empty_concept(self, client):
        resp = client.post("/cards", json={"concept_id": "", "question": "Q", "answer": "A"})
        assert resp.status_code == 422

    def test_task_empty_type(self, client):
        resp = client.post("/tasks", json={"type": "", "concept_id": "x"})
        assert resp.status_code == 422

    def test_card_bad_filename(self, client):
        # non-.html extension rejected by _safe_filename
        resp = client.get("/card/test.txt")
        assert resp.status_code == 400

    def test_review_due_limit_clamped(self, client):
        resp = client.get("/review/due?limit=999")
        assert resp.status_code == 200
        assert resp.json()["due_count"] <= 50
