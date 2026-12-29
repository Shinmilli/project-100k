import json
from typing import Any


def parse_json_object(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    parsed = json.loads(text.strip())
    if not isinstance(parsed, dict):
        raise ValueError("AI response must be a JSON object")
    if not isinstance(parsed.get("top_opportunities", []), list):
        raise ValueError("AI response has invalid top_opportunities")
    return parsed
