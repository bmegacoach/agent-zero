"""Auto-compaction (threshold-triggered).

When the top-level chat's history grows past a configurable fraction of the
chat model's context window, automatically run full compaction at the end of
the agent's turn (monologue_end) so the NEXT turn starts from a lean summary.
This prevents unbounded session growth (the 1000-message / multi-MB bloat that
degrades quality and causes repeat loops).

Config keys (plugins/_chat_compaction/default_config.yaml, user-overridable):
  auto_compact_enabled: true          # master switch
  auto_compact_ratio: 0.65            # compact when tokens >= ratio * chat ctx_length
  auto_compact_min_tokens: 20000      # never auto-compact a chat smaller than this
  use_chat_model: true                # summarize with chat model (else utility model)

The threshold is clamped to just under the per-turn compression ceiling
(ctx_history, default 0.7) so it can actually be reached, and floored at the
plugin's MIN_COMPACTION_TOKENS. Any failure is swallowed so a compaction
problem can never break the user's turn.
"""
from helpers.extension import Extension
from agent import LoopData


class AutoCompact(Extension):
    async def execute(self, loop_data: LoopData = LoopData(), **kwargs):
        agent = self.agent
        # only the top-level agent's own conversation (skip subordinates)
        if not agent or getattr(agent, "number", 0) != 0:
            return

        try:
            import helpers.plugins as plugins
            from plugins._chat_compaction.helpers.compactor import (
                get_compaction_stats,
                run_compaction,
                MIN_COMPACTION_TOKENS,
            )
            from plugins._model_config.helpers.model_config import get_chat_model_config

            context = agent.context

            cfg = plugins.get_plugin_config("_chat_compaction", agent=agent) or {}
            if not cfg.get("auto_compact_enabled", True):
                return

            ratio = float(cfg.get("auto_compact_ratio", 0.65) or 0.65)
            floor = int(cfg.get("auto_compact_min_tokens", 20000) or 20000)

            chat_cfg = get_chat_model_config(agent) or {}
            ctx_length = int(chat_cfg.get("ctx_length", 128000) or 128000)
            ctx_history = float(chat_cfg.get("ctx_history", 0.7) or 0.7)

            # keep the trigger reachable: strictly below the per-turn compression
            # ceiling (ctx_history) so history actually crosses it before the
            # lighter compressor caps it.
            effective_ratio = min(ratio, max(0.3, ctx_history - 0.05))
            threshold = max(int(ctx_length * effective_ratio), floor, MIN_COMPACTION_TOKENS + 1)

            stats = await get_compaction_stats(context)
            token_count = int(stats.get("token_count", 0) or 0)
            if token_count < threshold:
                return

            context.log.log(
                type="info",
                heading="Auto-compaction triggered",
                content=(
                    f"History ~{token_count:,} tokens ≥ {threshold:,} "
                    f"({int(effective_ratio * 100)}% of {ctx_length:,}). Compacting history..."
                ),
            )
            use_chat_model = bool(cfg.get("use_chat_model", True))
            await run_compaction(context, use_chat_model=use_chat_model)

        except Exception as e:
            try:
                self.agent.context.log.log(
                    type="warning",
                    heading="Auto-compaction skipped",
                    content=str(e)[:200],
                )
            except Exception:
                pass
