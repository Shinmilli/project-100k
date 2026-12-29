"""Collect a small set of signals from public, unauthenticated sources.

This first version uses documented/public feeds and the Hacker News Algolia API.
It does not log in, bypass access controls, scrape private communities, or post content.
"""

from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html import unescape
from typing import Any
from urllib.parse import urlparse

import httpx

from core.config import settings

HN_SEARCH_URL = "https://hn.algolia.com/api/v1/search_by_date"
GOOGLE_NEWS_RSS_URL = "https://news.google.com/rss/search"

HN_QUERIES = [
    ("looking for", "ask_hn"),
    ("alternative to", "story"),
    ("spreadsheet", "comment"),
    ("manual process", "comment"),
    ("how do you manage", "comment"),
]

REDDIT_FEEDS = [
    "https://www.reddit.com/r/smallbusiness/new/.rss?limit=15",
    "https://www.reddit.com/r/SaaS/new/.rss?limit=15",
    "https://www.reddit.com/r/Entrepreneur/new/.rss?limit=15",
]

KOREAN_NEWS_QUERIES = [
    "소상공인 업무 불편 반복 업무",
    "엑셀 수작업 업무 자동화",
    "예약 관리 프로그램 불편",
]

ATOM = "{http://www.w3.org/2005/Atom}"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"


def clean_text(value: str | None, limit: int = 2500) -> str:
    if not value:
        return ""
    value = re.sub(r"<[^>]+>", " ", unescape(value))
    value = re.sub(r"\s+", " ", value).strip()
    return value[:limit]


def _iso_or_none(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    except ValueError:
        return None


def parse_atom_feed(xml_text: str, source_name: str, source_type: str) -> list[dict[str, Any]]:
    """Parse public Atom/RSS-like feeds (Reddit and Google News)."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    entries = root.findall(f"{ATOM}entry")
    results: list[dict[str, Any]] = []
    for entry in entries:
        title = clean_text(entry.findtext(f"{ATOM}title"), 300)
        entry_id = clean_text(entry.findtext(f"{ATOM}id"), 500)
        published = _iso_or_none(
            entry.findtext(f"{ATOM}published") or entry.findtext(f"{ATOM}updated")
        )
        link = ""
        for link_node in entry.findall(f"{ATOM}link"):
            href = link_node.attrib.get("href", "")
            if href:
                link = href
                break

        summary = entry.findtext(f"{ATOM}summary") or ""
        content = entry.findtext(f"{ATOM}content") or entry.findtext(f"{CONTENT}encoded") or ""
        body = clean_text(content or summary, 2500)

        if not title or not (entry_id or link):
            continue

        stable = entry_id or link
        results.append(
            {
                "source": source_name,
                "source_type": source_type,
                "external_id": stable[:500],
                "title": title,
                "content": body,
                "url": link or stable,
                "published_at": published,
                "collected_at": datetime.now(timezone.utc).isoformat(),
                "metadata": {"feed_host": urlparse(link).netloc if link else ""},
            }
        )
    return results


def _fetch_hacker_news(client: httpx.Client, limit: int) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for query, tag in HN_QUERIES:
        response = client.get(
            HN_SEARCH_URL,
            params={"query": query, "tags": tag, "hitsPerPage": min(limit, 20)},
        )
        response.raise_for_status()
        payload = response.json()
        for hit in payload.get("hits", []):
            object_id = str(hit.get("objectID", "")).strip()
            if not object_id:
                continue
            body = clean_text(
                hit.get("comment_text") or hit.get("story_text") or "", 2500
            )
            title = clean_text(
                hit.get("title") or hit.get("story_title") or body[:180], 300
            )
            if not title:
                continue
            discussion_url = f"https://news.ycombinator.com/item?id={object_id}"
            external_url = hit.get("url") or hit.get("story_url") or discussion_url
            found[object_id] = {
                "source": "hacker_news",
                "source_type": "community",
                "external_id": object_id,
                "title": title,
                "content": body,
                "url": discussion_url if external_url == discussion_url else external_url,
                "published_at": _iso_or_none(hit.get("created_at")),
                "collected_at": datetime.now(timezone.utc).isoformat(),
                "metadata": {
                    "author": hit.get("author"),
                    "points": hit.get("points"),
                    "num_comments": hit.get("num_comments"),
                    "discussion_url": discussion_url,
                },
            }
    return list(found.values())


def collect_public_signals() -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Collect recent public signals; return signals plus per-source status."""
    limit = max(5, min(settings.research_items_per_source, 20))
    timeout = max(5.0, min(settings.research_timeout_seconds, 30.0))
    headers = {
        "User-Agent": "Project100K-MVP/0.1 (public-feed-reader; contact: not-configured)",
        "Accept": "application/json, application/atom+xml, application/rss+xml, text/xml;q=0.9, */*;q=0.8",
    }
    signals: list[dict[str, Any]] = []
    source_status: dict[str, str] = {}

    with httpx.Client(timeout=timeout, headers=headers, follow_redirects=True) as client:
        try:
            hn_items = _fetch_hacker_news(client, limit)
            signals.extend(hn_items)
            source_status["hacker_news"] = f"ok: {len(hn_items)} items"
        except Exception as exc:
            source_status["hacker_news"] = f"unavailable: {type(exc).__name__}"

        for feed_url in REDDIT_FEEDS:
            source_name = "reddit_" + feed_url.split("/r/")[-1].split("/")[0].lower()
            try:
                response = client.get(feed_url)
                response.raise_for_status()
                items = parse_atom_feed(response.text, source_name, "community")
                signals.extend(items[:limit])
                source_status[source_name] = f"ok: {len(items[:limit])} items"
            except Exception as exc:
                source_status[source_name] = f"unavailable: {type(exc).__name__}"

        for index, query in enumerate(KOREAN_NEWS_QUERIES, start=1):
            source_name = f"google_news_kr_{index}"
            try:
                response = client.get(
                    GOOGLE_NEWS_RSS_URL,
                    params={"q": query, "hl": "ko", "gl": "KR", "ceid": "KR:ko"},
                )
                response.raise_for_status()
                items = parse_atom_feed(response.text, source_name, "press_trend")
                signals.extend(items[:limit])
                source_status[source_name] = f"ok: {len(items[:limit])} items"
            except Exception as exc:
                source_status[source_name] = f"unavailable: {type(exc).__name__}"

    deduped: dict[tuple[str, str], dict[str, Any]] = {}
    for signal in signals:
        key = (signal["source"], signal["external_id"])
        deduped[key] = signal

    ordered = list(deduped.values())
    ordered.sort(key=lambda item: item.get("published_at") or "", reverse=True)
    return ordered[:80], source_status
