"""Stop alternating/variant response loops that exact-match detection misses."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from helpers.errors import HandledException
from helpers.extension import Extension
from helpers.print_style import PrintStyle

WINDOW = 6
THRESHOLD = 3
STATE_KEY = "_near_identical_response_window"


def _normalize(response: str) -> str:
    # Collapse whitespace and mask digits so counter-only / reformatted
    # variants of the same response hash identically.
    collapsed = re.sub(r"\s+", " ", response).strip().lower()
    return re.sub(r"\d+", "#", collapsed)


class NearIdenticalLoopGuard(Extension):
    """Catch A,B,A,B loops that _30_repeat_response cannot see.

    _30 only compares against the immediately preceding response, so an agent
    alternating between two near-identical answers never trips it and burns
    tokens until the context is exhausted. This keeps a short rolling window of
    normalized response hashes and stops the loop when one repeats often enough.
    """

    def execute(self, result_data: dict[str, Any] | None = None, **kwargs: Any) -> None:
        if not self.agent or not isinstance(result_data, dict):
            return
        if result_data.get("skip_default_processing"):
            return

        llm_result = result_data.get("llm_result")
        response = getattr(llm_result, "response", "")
        if not isinstance(response, str):
            return

        normalized = _normalize(response)
        if not normalized:
            return

        state = getattr(self.agent.loop_data, "params_persistent", None)
        if not isinstance(state, dict):
            return

        digest = hashlib.md5(normalized.encode()).hexdigest()
        window = state.get(STATE_KEY)
        if not isinstance(window, list):
            window = []
        window = (window + [digest])[-WINDOW:]
        state[STATE_KEY] = window

        if window.count(digest) < THRESHOLD:
            return

        stop_message = (
            f"⛔ Repetition loop detected: near-identical response {THRESHOLD}x "
            f"within {WINDOW} turns (alternating/variant loop). Agent auto-stopped "
            "to prevent token burn. Give a different approach or new guidance."
        )
        self.agent.context.log.log(type="error", content=stop_message)
        PrintStyle(font_color="red", padding=True).print(stop_message)
        raise HandledException(stop_message)
