"""
LearnMate API — FastAPI server.
Start: uv run python server.py (default port 8899)
Auto-loads env from .env file.
"""
import os
import re
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

# Load .env from project root
_env_path = Path(__file__).resolve().parent.parent / ".env"
if _env_path.exists():
    load_dotenv(_env_path)

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator

import store
import sm2

app = FastAPI(title="LearnMate API", version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

WEB_DIR = Path(__file__).parent.parent / "web"
if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")
app.mount("/materials-html", StaticFiles(directory=str(store.MATERIALS_DIR)), name="materials_html")

FNAME_RE = re.compile(r"^[a-zA-Z0-9_\-\. ]+\.html$")  # Only safe filenames


# ═══════════════════════════════════════════════════════
#  Helpers
# ═══════════════════════════════════════════════════════

def _safe_filename(filename: str) -> str:
    """Reject path traversal and non-html filenames."""
    name = Path(filename).name  # strip any directory components
    if not FNAME_RE.match(name):
        raise HTTPException(400, "无效的文件名")
    return name


# ═══════════════════════════════════════════════════════
#  Models
# ═══════════════════════════════════════════════════════

class MaterialItem(BaseModel):
    filename: str; title: str; preview: str; size: int; modified: float = 0

class MaterialListResponse(BaseModel):
    total: int; items: list[MaterialItem]

class CardMetaResponse(BaseModel):
    filename: str; title: str; url: str; size: int

class ReviewItem(BaseModel):
    review_id: str; concept: str; sm2_stage: int; days_since_last: int; source_question: str

class DueReviewsResponse(BaseModel):
    due_count: int; items: list[ReviewItem]

class ReviewSubmitRequest(BaseModel):
    review_id: str; quality: int

    @field_validator("quality")
    @classmethod
    def quality_range(cls, v: int) -> int:
        if not 0 <= v <= 5:
            raise ValueError("quality 必须在 0-5 之间")
        return v

class ReviewSubmitResponse(BaseModel):
    concept: str; new_stage: int; next_review: str; message: str

class CreateCardRequest(BaseModel):
    concept_id: str; question: str; answer: str
    source_article_id: str = ""; source_block: str = ""

    @field_validator("concept_id", "question", "answer")
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("不能为空")
        return v.strip()

class CreateTaskRequest(BaseModel):
    type: str; concept_id: str = ""; payload: dict = {}

    @field_validator("type")
    @classmethod
    def type_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("任务类型不能为空")
        return v.strip()


# ═══════════════════════════════════════════════════════
#  Global error handler
# ═══════════════════════════════════════════════════════

@app.exception_handler(Exception)
async def global_exc(_req: Request, exc: Exception):
    if isinstance(exc, HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    return JSONResponse(status_code=500, content={"detail": "内部错误"})


# ═══════════════════════════════════════════════════════
#  Endpoints
# ═══════════════════════════════════════════════════════

@app.get("/materials", response_model=MaterialListResponse)
async def list_materials():
    items = store.list_materials()
    return MaterialListResponse(total=len(items), items=[
        MaterialItem(filename=m["filename"], title=m["title"], preview=m["preview"], size=m["size"], modified=m["modified"])
        for m in items
    ])

@app.get("/card/{filename}")
async def get_card(filename: str):
    name = _safe_filename(filename)
    html = store.read_material_html(name)
    if html is None: raise HTTPException(404, "资料不存在")
    return HTMLResponse(content=html)

@app.get("/card/{filename}/meta", response_model=CardMetaResponse)
async def get_card_meta(filename: str):
    """JSON metadata for TS extension (open_card tool)."""
    name = _safe_filename(filename)
    html = store.read_material_html(name)
    if html is None: raise HTTPException(404, "资料不存在")
    port = os.environ.get("LEARNMATE_PORT", "8899")
    return CardMetaResponse(
        filename=name,
        title=Path(name).stem.replace("-", " ").replace("_", " ").title(),
        url=f"http://127.0.0.1:{port}/static/card.html?file={quote(name)}",
        size=len(html),
    )

# ── Review ────────────────────────────────────────────

@app.get("/review/due", response_model=DueReviewsResponse)
async def get_due_reviews(limit: int = 10):
    limit = max(1, min(limit, 50))  # clamp
    items = sm2.get_due_reviews(limit)
    return DueReviewsResponse(due_count=len(items), items=[
        ReviewItem(review_id=r["review_id"], concept=r["concept"], sm2_stage=r["sm2_stage"],
                   days_since_last=r["days_since_last"], source_question=r["source_question"]) for r in items
    ])

@app.post("/review/submit", response_model=ReviewSubmitResponse)
async def submit_review(req: ReviewSubmitRequest):
    result = sm2.process_review(req.review_id, req.quality)
    return ReviewSubmitResponse(concept=result["card_id"], new_stage=result["new_stage"],
                                next_review=result["next_review"], message=result["message"])

# ── Cards ─────────────────────────────────────────────

@app.post("/cards")
async def create_card(req: CreateCardRequest):
    cid = store.create_card(req.concept_id, req.question, req.answer, req.source_article_id, req.source_block)
    sm2.process_review(cid, quality=0)
    store.log_activity("card_create", cid, {"card_id": cid})
    return {"id": cid, "status": "created"}

@app.get("/cards")
async def list_cards(concept_id: str = "", limit: int = 50):
    limit = max(1, min(limit, 200))  # clamp
    cards = store.list_cards(concept_id, limit)
    return {"total": len(cards), "items": cards}

# ── Tasks ─────────────────────────────────────────────

@app.post("/tasks")
async def create_task(req: CreateTaskRequest):
    tid = store.create_task(req.type, req.concept_id, req.payload)
    return {"id": tid, "status": "pending"}

@app.get("/tasks/pending")
async def get_pending(limit: int = 5):
    limit = max(1, min(limit, 20))
    return {"tasks": store.get_pending_tasks(limit)}

@app.put("/tasks/{task_id}")
async def update_task(task_id: str, status: str = "done", result: str = ""):
    if not task_id.strip():
        raise HTTPException(400, "task_id 不能为空")
    store.update_task(task_id, status, result)
    return {"id": task_id, "status": status}

# ── Dashboard ─────────────────────────────────────────

@app.get("/dashboard")
async def get_dashboard():
    cards = store.list_cards()
    due = store.get_due_reviews()
    mats = store.list_materials()
    return {
        "total_cards": len(cards), "due_reviews": len(due), "total_materials": len(mats),
        "cards": cards[:10], "due_items": due[:5], "materials": mats[:10],
    }

# ═══════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("LEARNMATE_PORT", "8899")))
