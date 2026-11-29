import logging
from time import perf_counter

from aiogram import BaseMiddleware

from .keyboards import MENU_ACTIONS

logger = logging.getLogger(__name__)
PREFIXES = {
    "jobsearch:more:": "search.more_results",
    "jobsearch:repeat:": "search.repeat",
    "jobsearch:edit:": "search.edit_filters",
    "jobsearch:subscribe:": "subscriptions.from_search",
    "hours:": "settings.notification_time",
    "ssrc_": "search.choose_source",
    "bsrc_": "subscriptions.choose_source",
}


class AuditMiddleware(BaseMiddleware):
    def __init__(self, db):
        self.db = db

    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        callback = getattr(data.get("handler"), "callback", None)
        if not user or user.is_bot or not callback or callback.__module__.endswith(".admin"):
            return await handler(event, data)
        name = callback.__name__
        action = f"{callback.__module__.rsplit('.', 1)[-1]}.{name}"
        if name == "navigate":
            action = f"menu.{MENU_ACTIONS.get(event.text, 'unknown')}"
        payload = getattr(event, "data", None) or ""
        for prefix, label in PREFIXES.items():
            if payload.startswith(prefix):
                action = label
                break
        start = perf_counter()
        outcome = "handled"
        try:
            return await handler(event, data)
        except Exception:
            outcome = "error"
            raise
        finally:
            try:
                with self.db.conn() as conn:
                    conn.execute(
                        "INSERT INTO usage_events (user_id,action,outcome,duration_ms) VALUES (?,?,?,?)",
                        (user.id,action,outcome,round((perf_counter()-start)*1000)),
                    )
            except Exception:
                logger.exception("Could not record usage event")

    def prune(self):
        with self.db.conn() as conn:
            conn.execute("DELETE FROM usage_events WHERE occurred_at < datetime('now','-30 days')")
