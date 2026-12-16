"""X search through DeepSpace (``twitterapi/search-tweets``).

The default X backend ("deepspace"). Every lane is one advanced-search call
per query with ``since:``/``until:`` window operators: the topic lane runs
one call per query variant, the person lanes one ``from:handle`` (FROM) or
``@handle -from:handle`` (ABOUT) call per handle. Query expansion and tweet
parsing are shared with the Xquik backend, whose tweet payload has the same
shape.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from . import deepspace, log, xquik
from .dates import x_date_filters

ENDPOINT = "twitterapi/search-tweets"


def _log(msg: str) -> None:
    log.source_log("X", msg, tty_only=False)


def _stopped(deadline: float | None, cancel: Any) -> bool:
    return (cancel is not None and cancel.is_set()) or (deadline is not None and time.monotonic() >= deadline)


def _search(
    query: str,
    window: tuple[str, str],
    *,
    relevance_query: str,
    id_prefix: str,
    seen_ids: set[str],
    index_offset: int,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """One search call; returns parsed items not already in ``seen_ids``."""
    data = deepspace.call(ENDPOINT, {"query": f"{query} {x_date_filters(*window)}", "queryType": "Top"})
    items: List[Dict[str, Any]] = []
    for tweet in (data or {}).get("tweets") or []:
        if len(items) >= limit or not isinstance(tweet, dict):
            continue
        tweet_id = xquik._clean_tweet_id(tweet.get("id"))
        if not tweet_id or tweet_id in seen_ids:
            continue
        author = tweet.get("author") if isinstance(tweet.get("author"), dict) else {}
        # twitterapi names the handle ``userName``; the shared parser reads ``username``.
        tweet = {**tweet, "author": {**author, "username": author.get("userName") or author.get("username")}}
        item = xquik._parse_tweet(
            tweet, index_offset + len(items), relevance_query, id_prefix=id_prefix, window=window,
        )
        if item:
            seen_ids.add(tweet_id)
            items.append(item)
    return items


def search_x(
    topic: str,
    from_date: str,
    to_date: str,
    depth: str = "default",
    deadline: float | None = None,
    cancel: Any = None,
) -> Dict[str, Any]:
    """Topic lane. Returns ``{"items": [...], "error"?: str}``."""
    items: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    errors: List[str] = []
    for query_text in xquik.expand_xquik_queries(topic, depth):
        if _stopped(deadline, cancel):
            return {"items": items, "error": "X research cancelled or timed out"}
        safe_query = xquik._sanitize_topic_query(query_text)
        if not safe_query:
            continue
        _log(f"Searching via DeepSpace: {safe_query}")
        try:
            items.extend(_search(
                safe_query, (from_date, to_date), relevance_query=query_text,
                id_prefix="XT", seen_ids=seen_ids, index_offset=len(items),
            ))
        except Exception as exc:
            errors.append(f"deepspace: {exc}")
    if not items and errors:
        return {"items": [], "error": errors[0]}
    return {"items": items}


def _handle_lane(
    handles: List[str],
    build_query,
    from_date: str,
    to_date: str,
    *,
    topic: str,
    count_per: int,
    id_prefix: str,
    failure_out: Optional[List[str]],
    deadline: float | None,
    cancel: Any,
) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_handles: set[str] = set()
    for raw in handles:
        if _stopped(deadline, cancel):
            if failure_out is not None:
                failure_out.append("DeepSpace X research cancelled or timed out")
            break
        handle = xquik._validated_handle(raw, id_prefix)
        if not handle or handle.lower() in seen_handles:
            continue
        seen_handles.add(handle.lower())
        try:
            items.extend(_search(
                build_query(handle), (from_date, to_date), relevance_query=topic,
                id_prefix=id_prefix, seen_ids=seen_ids, index_offset=len(items), limit=count_per,
            ))
        except Exception as exc:
            if failure_out is not None:
                failure_out.append(f"DeepSpace X search for @{handle} failed: {exc}")
    return items


def search_handles(
    handles: List[str],
    topic: str,
    from_date: str,
    to_date: str,
    *,
    count_per: int = 8,
    failure_out: Optional[List[str]] = None,
    deadline: float | None = None,
    cancel: Any = None,
) -> List[Dict[str, Any]]:
    """FROM lane: posts authored by each handle; ``topic`` only ranks them."""
    return _handle_lane(
        handles, lambda h: f"from:{h}", from_date, to_date, topic=topic, count_per=count_per,
        id_prefix="XF", failure_out=failure_out, deadline=deadline, cancel=cancel,
    )


def search_mentions(
    handles: List[str],
    from_date: str,
    to_date: str,
    *,
    topic: str = "",
    count_per: int = 5,
    failure_out: Optional[List[str]] = None,
    deadline: float | None = None,
    cancel: Any = None,
) -> List[Dict[str, Any]]:
    """ABOUT lane: posts by others that mention each handle."""
    return _handle_lane(
        handles, lambda h: f"@{h} -from:{h}", from_date, to_date, topic=topic, count_per=count_per,
        id_prefix="XA", failure_out=failure_out, deadline=deadline, cancel=cancel,
    )
