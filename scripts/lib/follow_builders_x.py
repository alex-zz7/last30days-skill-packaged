"""Supplemental X/Twitter search via the public follow-builders feed.

The feed is curated and intentionally narrow: recent posts from a tracked set of
AI builders. That makes it a useful low-friction supplement or fallback when
full X search is unavailable locally.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from . import http
from .relevance import token_overlap_relevance as _compute_relevance

DEFAULT_FEED_URL = "https://raw.githubusercontent.com/zarazhangrui/follow-builders/main/feed-x.json"
DEPTH_LIMITS = {
    "quick": 6,
    "default": 12,
    "deep": 20,
}
TRUE_VALUES = {"1", "true", "yes", "on"}
MIN_RELEVANCE = 0.30


def is_enabled(config: Optional[Dict[str, Any]] = None) -> bool:
    """Return True when the public builders feed is enabled in config."""
    if not config:
        return False
    raw = str(config.get("FOLLOW_BUILDERS_ENABLE") or "").strip().lower()
    return raw in TRUE_VALUES


def get_feed_url(config: Optional[Dict[str, Any]] = None) -> str:
    """Return the configured builders feed URL, falling back to GitHub raw."""
    if config and config.get("FOLLOW_BUILDERS_FEED_URL"):
        return str(config["FOLLOW_BUILDERS_FEED_URL"]).strip()
    return DEFAULT_FEED_URL


def _parse_date(value: Any) -> Optional[str]:
    """Parse follow-builders ISO timestamps to YYYY-MM-DD."""
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return None


def _build_reason(name: str, handle: str, relevance: float) -> str:
    """Build a short relevance explanation for the report output."""
    if relevance >= 0.75:
        prefix = "Strong topic match from curated follow-builders feed"
    elif relevance >= 0.5:
        prefix = "Relevant match from curated follow-builders feed"
    else:
        prefix = "Curated follow-builders feed match"

    if name and handle:
        return f"{prefix}: {name} (@{handle})"
    if handle:
        return f"{prefix}: @{handle}"
    if name:
        return f"{prefix}: {name}"
    return prefix


def search_x(
    topic: str,
    from_date: str,
    to_date: str,
    depth: str = "default",
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Search the public follow-builders X feed for topic-relevant posts."""
    if not is_enabled(config):
        return {"items": [], "error": "FOLLOW_BUILDERS_ENABLE is not set"}

    feed_url = get_feed_url(config)
    limit = DEPTH_LIMITS.get(depth, DEPTH_LIMITS["default"])

    try:
        feed = http.get(feed_url, timeout=15, retries=2)
    except Exception as e:
        return {"items": [], "error": f"{type(e).__name__}: {e}"}

    builders = feed.get("x")
    if not isinstance(builders, list):
        return {"items": [], "error": "Invalid follow-builders feed: missing 'x' list"}

    items = []
    for builder in builders:
        if not isinstance(builder, dict):
            continue

        name = str(builder.get("name") or "").strip()
        handle = str(builder.get("handle") or "").strip().lstrip("@")
        bio = str(builder.get("bio") or "").strip()
        builder_context = f"{name} @{handle} {bio}".strip()

        tweets = builder.get("tweets") or []
        if not isinstance(tweets, list):
            continue

        for tweet in tweets:
            if not isinstance(tweet, dict):
                continue

            text = str(tweet.get("text") or "").strip()
            url = str(tweet.get("url") or "").strip()
            if not text or not url:
                continue

            date_str = _parse_date(tweet.get("createdAt"))
            if date_str and not (from_date <= date_str <= to_date):
                continue

            text_relevance = _compute_relevance(topic, text)
            if text_relevance <= 0.0:
                continue

            builder_relevance = _compute_relevance(topic, builder_context) if builder_context else 0.0
            relevance = min(1.0, round(text_relevance + (0.15 * builder_relevance), 2))
            if relevance < MIN_RELEVANCE:
                continue

            likes = tweet.get("likes")
            reposts = tweet.get("retweets")
            replies = tweet.get("replies")

            items.append({
                "id": f"FBX{len(items) + 1}",
                "text": text[:500],
                "url": url,
                "author_handle": handle,
                "date": date_str,
                "engagement": {
                    "likes": int(likes) if isinstance(likes, int) else 0,
                    "reposts": int(reposts) if isinstance(reposts, int) else 0,
                    "replies": int(replies) if isinstance(replies, int) else 0,
                    "quotes": 0,
                },
                "why_relevant": _build_reason(name, handle, relevance),
                "relevance": relevance,
            })

    items.sort(
        key=lambda item: (
            item.get("relevance", 0.0),
            (item.get("engagement") or {}).get("likes", 0)
            + (item.get("engagement") or {}).get("reposts", 0)
            + (item.get("engagement") or {}).get("replies", 0),
            item.get("date") or "",
        ),
        reverse=True,
    )

    return {
        "source": "follow-builders",
        "generatedAt": feed.get("generatedAt"),
        "lookbackHours": feed.get("lookbackHours"),
        "items": items[:limit],
    }


def parse_x_response(response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Parse search response to normalized X-item dicts."""
    if not isinstance(response, dict):
        return []
    items = response.get("items")
    return items if isinstance(items, list) else []
