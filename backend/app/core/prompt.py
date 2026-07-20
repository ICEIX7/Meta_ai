from pathlib import Path

BASE = Path(__file__).parent.parent / "prompts"


def load_prompt(
    name: str,
):

    return (BASE / f"{name}.txt").read_text(encoding="utf-8")
