"""Review / analyst labelling routes."""

from fastapi import APIRouter
from pydantic import BaseModel
from db import queries
from db.connection import get_cursor

router = APIRouter()


class LabelRequest(BaseModel):
    label: int   # 0 = FP, 1 = TP
    feedback: str = ""


@router.get("/reviews/pending")
def get_pending_reviews(limit: int = 50):
    try:
        cases = queries.get_pending_review_cases(limit=limit)

        # Enrich with customer + watchlist names
        enriched = []
        for c in cases:
            customer_name = ""
            watchlist_name = ""
            with get_cursor() as cur:
                cur.execute("SELECT name FROM customers WHERE customer_id = %s",
                            (c["customer_id"],))
                r = cur.fetchone()
                if r:
                    customer_name = r[0]
                if c["watchlist_id"]:
                    cur.execute("SELECT name FROM watchlist WHERE watchlist_id = %s",
                                (c["watchlist_id"],))
                    r = cur.fetchone()
                    if r:
                        watchlist_name = r[0]
            enriched.append({
                **c,
                "customer_name": customer_name,
                "watchlist_name": watchlist_name,
            })
        return {"items": enriched, "total": len(enriched)}
    except Exception as e:
        return {"items": [], "total": 0, "error": str(e)}


@router.post("/reviews/{case_id}/label")
def label_case(case_id: str, body: LabelRequest):
    try:
        ok = queries.update_case_label(case_id, body.label, body.feedback)
        return {"success": ok, "case_id": case_id, "label": body.label}
    except Exception as e:
        return {"success": False, "error": str(e)}
