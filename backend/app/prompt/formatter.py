from app.context.context import AIContext
from app.memory.models import MemoryMessage


class PromptFormatter:

    def format_context(
        self,
        context: AIContext,
    ) -> str:

        text = []

        # -----------------------------
        # Desktop
        # -----------------------------
        text.append("=== Desktop ===")
        text.append(f"Focused App: {context.desktop.focused_app}")
        text.append(f"Running Apps: {', '.join(context.desktop.running_apps)}")

        # -----------------------------
        # Browser
        # -----------------------------
        text.append("")
        text.append("=== Browser ===")

        pages = context.browser.pages

        if pages:

            current = pages[0]

            text.append(f"Browser: {current.browser}")
            text.append(f"Title: {current.title}")
            text.append(f"URL: {current.url}")

            text.append("")
            text.append("Tabs:")

            for page in pages:
                text.append(f"- {page.title}")

        return "\n".join(text)

    def format_history(
        self,
        history: list[MemoryMessage],
    ) -> str:

        if not history:
            return ""

        text = []

        for message in history:

            role = message.role.capitalize()

            text.append(f"{role}: {message.content}")

        return "\n".join(text)


prompt_formatter = PromptFormatter()
