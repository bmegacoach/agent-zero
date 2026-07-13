"""
Vision auto-switch (custom, Troy 2026-07-08).

The default chat model (tencent/hy3:free) is text-only. When a user attaches an
image, Agent Zero strips the image from history for non-vision models
(helpers/history._get_max_embeds -> 0), so the agent is left blind and tends to
loop trying to OCR the file instead of just seeing it.

This runs at user_message_ui (before the monologue starts), inspects the freshly
uploaded attachment paths, and:
  * if an image is attached -> sets a per-chat override to a vision preset so the
    image survives history rendering AND a vision model answers it;
  * if no image is attached -> retires ONLY the override it created, so the free
    default model resumes.
A manual override the user chose in the UI is never touched.
"""

from helpers.extension import Extension
from helpers.print_style import PrintStyle

# Must match a preset name in usr/plugins/_model_config/presets.yaml
VISION_PRESET = "Auto-Vision (qwen3-vl)"
OVERRIDE_KEY = "chat_model_override"
AUTO_MARKER = "_auto_vision"
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tiff", ".heic")


def _is_image_path(path) -> bool:
    if not isinstance(path, str):
        return False
    return path.lower().split("?")[0].strip().endswith(IMAGE_EXTS)


class VisionAutoSwitch(Extension):
    async def execute(self, data: dict | None = None, **kwargs):
        agent = self.agent
        if not agent or data is None:
            return

        try:
            paths = data.get("attachment_paths") or []
            has_image = any(_is_image_path(p) for p in paths)

            current = agent.context.get_data(OVERRIDE_KEY)
            is_ours = isinstance(current, dict) and current.get(AUTO_MARKER)

            if has_image:
                # respect a manual (non-auto) override the user chose themselves
                if current and not is_ours:
                    return
                if not (is_ours and current.get("preset_name") == VISION_PRESET):
                    agent.context.set_data(
                        OVERRIDE_KEY,
                        {"preset_name": VISION_PRESET, AUTO_MARKER: True},
                    )
                    PrintStyle(font_color="#00BFFF", bold=True).print(
                        f"[vision-autoswitch] image attached -> {VISION_PRESET}"
                    )
            elif is_ours:
                # no image this turn: retire only our own auto override
                agent.context.set_data(OVERRIDE_KEY, None)
                PrintStyle(font_color="#888888").print(
                    "[vision-autoswitch] no image -> default model"
                )
        except Exception as e:
            PrintStyle(font_color="red").print(
                f"[vision-autoswitch] error (ignored): {e}"
            )
