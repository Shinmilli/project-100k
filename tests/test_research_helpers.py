from core.json_tools import parse_json_object


def test_parse_json_object():
    parsed = parse_json_object('{"top_opportunities": [], "executive_summary": "No evidence yet"}')
    assert parsed["top_opportunities"] == []


def test_parse_json_rejects_non_object():
    try:
        parse_json_object("[1, 2, 3]")
    except ValueError:
        return
    raise AssertionError("Expected ValueError")
