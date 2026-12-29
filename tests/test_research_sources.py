from core.research_sources import clean_text, parse_atom_feed


def test_clean_text_removes_html_and_collapses_spaces():
    assert clean_text("<p>Hello&nbsp; world</p>") == "Hello world"


def test_parse_atom_feed_returns_public_signal():
    xml = """<?xml version='1.0' encoding='UTF-8'?>
    <feed xmlns='http://www.w3.org/2005/Atom'>
      <entry>
        <id>tag:example.com,2026:post-1</id>
        <title>Manual work is taking too long</title>
        <updated>2026-12-29T10:00:00Z</updated>
        <link href='https://example.com/post-1'/>
        <summary><![CDATA[<p>We still use spreadsheets.</p>]]></summary>
      </entry>
    </feed>"""
    results = parse_atom_feed(xml, "test_source", "community")
    assert len(results) == 1
    assert results[0]["title"] == "Manual work is taking too long"
    assert results[0]["content"] == "We still use spreadsheets."
    assert results[0]["url"] == "https://example.com/post-1"
    assert results[0]["source_type"] == "community"


def test_parse_invalid_feed_returns_empty_list():
    assert parse_atom_feed("not xml", "bad_source", "community") == []
