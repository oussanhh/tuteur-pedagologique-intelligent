"""Load editable NLP prompts from the application prompt directory."""
import json
from pathlib import Path
from typing import Any


PROMPT_DIRECTORY = Path(__file__).resolve().parents[1] / "prompts"


def load_prompt(filename: str, fallback: str) -> str:
    """Return an external prompt when present, with a packaged fallback."""
    path = PROMPT_DIRECTORY / filename
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return fallback


def load_prompt_map(filename: str, fallback: dict[str, str]) -> dict[str, str]:
    """Load a JSON object of named prompt templates."""
    path = PROMPT_DIRECTORY / filename
    try:
        data: Any = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return fallback
    if not isinstance(data, dict) or not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in data.items()
    ):
        raise ValueError(f"Invalid prompt map: {path}")
    return data
