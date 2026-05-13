"""Monitor control routes."""

from fastapi import APIRouter
from db.connection import get_cursor

router = APIRouter()

# Shared state — set by server.py startup
_monitor_state = {"running": False, "poll_interval": 5.0, "processed_today": 0}


def set_monitor_running(val: bool):
    _monitor_state["running"] = val


def increment_processed():
    _monitor_state["processed_today"] += 1


@router.get("/monitor/status")
def monitor_status():
    try:
        with get_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM customers WHERE address_change_processed = FALSE "
                "AND address_change_detected_at IS NOT NULL"
            )
            pending = cur.fetchone()[0]
    except Exception:
        pending = 0

    return {
        "running": _monitor_state["running"],
        "poll_interval": _monitor_state["poll_interval"],
        "processed_today": _monitor_state["processed_today"],
        "pending_changes": pending,
    }
