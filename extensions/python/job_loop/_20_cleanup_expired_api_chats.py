from datetime import datetime, timedelta, timezone
from typing import Any

from agent import AgentContext
from helpers import persist_chat
from helpers.extension import Extension
from helpers.print_style import PrintStyle
from helpers.state_monitor_integration import mark_dirty_all


CHECK_INTERVAL = timedelta(hours=1)
LIFETIME_KEY = "lifetime_hours"


class CleanupExpiredApiChats(Extension):
    _last_check: datetime | None = None

    async def execute(self, data: dict[str, Any] | None = None, **kwargs):
        now = datetime.now(timezone.utc)
        if type(self)._last_check and now - type(self)._last_check < CHECK_INTERVAL:
            return
        type(self)._last_check = now

        removed = 0
        for context in list(AgentContext.all()):
            lifetime_hours = context.get_data(LIFETIME_KEY)
            if lifetime_hours is None:
                continue

            try:
                lifetime = timedelta(hours=float(lifetime_hours))
            except (TypeError, ValueError):
                PrintStyle.error(
                    f"Invalid chat lifetime for {context.id}: {lifetime_hours}"
                )
                continue

            if lifetime <= timedelta(0) or context.is_running():
                continue

            last_message = _as_utc(context.last_message)
            if now - last_message <= lifetime:
                continue

            try:
                # ARCHIVE BEFORE DELETING. This used to call remove_chat() straight
                # away, which permanently destroyed real work whenever a chat picked
                # up a lifetime (every /api/message chat used to default to 24h).
                # Cleanup still clears the active list - it just stops being lossy.
                _archive_chat_dir(context.id)
                context.reset()
                AgentContext.remove(context.id)
                persist_chat.remove_chat(context.id)
                removed += 1
                PrintStyle().print(f"Archived + cleaned up expired API chat: {context.id}")
            except Exception as e:
                PrintStyle.error(f"Failed to cleanup expired API chat {context.id}: {e}")

        if removed:
            mark_dirty_all(reason="job_loop.CleanupExpiredApiChats")


def _archive_chat_dir(ctxid: str) -> None:
    """Copy usr/chats/<ctxid> to usr/chats_archive/<ctxid>-expired-<stamp>.

    Best-effort: a failure here must never stop the cleanup itself.
    """
    import os
    import shutil

    try:
        from python.helpers import files  # type: ignore
        base = files.get_abs_path("usr")
    except Exception:
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "usr")
        base = os.path.abspath(base)

    src = os.path.join(base, "chats", ctxid)
    if not os.path.isdir(src):
        return
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(base, "chats_archive", f"{ctxid}-expired-{stamp}")
    try:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copytree(src, dest)
    except Exception as e:
        PrintStyle.error(f"Could not archive chat {ctxid} before cleanup: {e}")


def _as_utc(value: datetime | None) -> datetime:
    if value is None:
        return datetime.fromtimestamp(0, timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
