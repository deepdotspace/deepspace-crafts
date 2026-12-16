"""Reddit search through DeepSpace for the v3 pipeline.

One Apify run (automation-lab/reddit-scraper, via ``deepspace``) searches
Reddit for the expanded topic queries and any pre-resolved subreddits, and
returns each post with its top comments.
"""

import contextlib
import contextvars
import copy
import math
import threading
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, Dict, Iterator, List, Optional
from urllib.parse import quote_plus

def _as_dict_list(value: Any) -> List[Dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _is_finite_int(value: int) -> bool:
    try:
        return math.isfinite(float(value))
    except OverflowError:
        return False


def _coerce_int_or_none(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if _is_finite_int(value) else None
    if isinstance(value, float):
        return int(value) if math.isfinite(value) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            parsed = int(text)
        except ValueError:
            return None
        return parsed if _is_finite_int(parsed) else None
    return None


def _coerce_int(value: Any, default: int = 0) -> int:
    coerced = _coerce_int_or_none(value)
    return default if coerced is None else coerced


def _first_int(*values: Any, default: int = 0) -> int:
    for v in values:
        coerced = _coerce_int_or_none(v)
        if coerced is not None:
            return coerced
    return default


def _coerce_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            num = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return num if math.isfinite(num) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            num = float(text)
        except (ValueError, OverflowError):
            return None
        return num if math.isfinite(num) else None
    return None


def _coerce_text(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return ""
    return value if isinstance(value, str) else str(value)

from . import dates, deepspace, health, http, log, snippet

APIFY_ACTOR = "automation-lab/reddit-scraper"

# Reddit's highest-upvote content (relationship drama, AITA, viral news) often
# has near-zero topic overlap. Engagement-only ranking floats it above on-topic
# posts, especially on bare global searches where no subreddits were resolved
# upstream. A relevance floor + relevance-first ranking (see _relevance_rank_key
# below and RELEVANCE_FLOOR / MIN_ON_TOPIC in relevance.py) keeps an off-topic
# viral post from ever outranking an on-topic one.

# Depth configurations: how many API calls per phase
DEPTH_CONFIG = {
    "quick": {"searches": 1, "subreddit_searches": 2, "posts_per_search": 5, "comments_per_post": 3},
    "default": {"searches": 2, "subreddit_searches": 3, "posts_per_search": 6, "comments_per_post": 3},
    "deep": {"searches": 3, "subreddit_searches": 5, "posts_per_search": 8, "comments_per_post": 5},
}

from .query import extract_core_subject as _query_extract, infer_query_intent
from .relevance import token_overlap_relevance, RELEVANCE_FLOOR, MIN_ON_TOPIC


# Reddit-specific noise words (preserves original smaller set)
NOISE_WORDS = frozenset({
    'best', 'top', 'good', 'great', 'awesome', 'killer',
    'latest', 'new', 'news', 'update', 'updates',
    'trending', 'hottest', 'popular',
    'practices', 'features', 'tips',
    'recommendations', 'advice',
    'prompt', 'prompts', 'prompting',
    'methods', 'strategies', 'approaches',
    'how', 'to', 'the', 'a', 'an', 'for', 'with',
    'of', 'in', 'on', 'is', 'are', 'what', 'which',
    'guide', 'tutorial', 'using',
})


def _log(msg: str):
    log.source_log("Reddit", msg, tty_only=False)


# Run-scoped spend bound for paid DeepSpace Reddit calls. Pool workers inherit
# it via http.submit_with_context so an abandoned backfill thread stops before
# starting additional paid subreddit/global searches or comment fetches.
@dataclass(frozen=True)
class _SCSpendLimit:
    deadline: Optional[float] = None
    cancels: tuple[threading.Event, ...] = ()


_sc_spend_limit: contextvars.ContextVar[Optional[_SCSpendLimit]] = (
    contextvars.ContextVar("reddit_sc_spend_limit", default=None)
)

# Shared mutable [bool] flag owned by search_and_enrich_memo and inherited by
# pool workers via http.submit_with_context. Flipped to True right before any
# paid DeepSpace call so mid-spend timeouts are cached and never
# paid for twice, while pre-spend cancellations stay uncached.
_sc_paid_started: contextvars.ContextVar[Optional[list[bool]]] = (
    contextvars.ContextVar("reddit_sc_paid_started", default=None)
)

_SC_STOPPED_MSG = "DeepSpace Reddit search cancelled or timed out"


def _mark_sc_paid_started() -> None:
    flag = _sc_paid_started.get()
    if flag is not None:
        flag[0] = True


@contextlib.contextmanager
def sc_spend_until(
    *,
    deadline: Optional[float] = None,
    cancel: Optional[threading.Event] = None,
) -> Iterator[None]:
    """Refuse paid DeepSpace Reddit HTTP calls once ``cancel`` or ``deadline`` fires.

    Nested contexts tighten the deadline and accumulate cancel events so both
    external run cancellation and backfill-local abandonment stop paid spend.
    """
    outer = _sc_spend_limit.get()
    merged_deadline = deadline
    cancels: list[threading.Event] = []
    if outer is not None:
        if outer.deadline is not None:
            merged_deadline = (
                outer.deadline
                if merged_deadline is None
                else min(outer.deadline, merged_deadline)
            )
        cancels.extend(outer.cancels)
    if cancel is not None and cancel not in cancels:
        cancels.append(cancel)
    token = _sc_spend_limit.set(_SCSpendLimit(deadline=merged_deadline, cancels=tuple(cancels)))
    try:
        yield
    finally:
        _sc_spend_limit.reset(token)


def _effective_spend_limit(
    deadline_monotonic: float | None = None,
    cancel: threading.Event | None = None,
) -> tuple[float | None, tuple[threading.Event, ...]]:
    limit = _sc_spend_limit.get()
    eff_deadline = deadline_monotonic
    cancels: list[threading.Event] = []
    if limit is not None:
        if limit.deadline is not None:
            eff_deadline = (
                limit.deadline
                if eff_deadline is None
                else min(eff_deadline, limit.deadline)
            )
        cancels.extend(limit.cancels)
    if cancel is not None and cancel not in cancels:
        cancels.append(cancel)
    return eff_deadline, tuple(cancels)


def _sc_spend_stopped(
    deadline_monotonic: float | None = None,
    cancel: threading.Event | None = None,
) -> bool:
    eff_deadline, cancels = _effective_spend_limit(deadline_monotonic, cancel)
    if any(ev.is_set() for ev in cancels):
        return True
    return eff_deadline is not None and time.monotonic() >= eff_deadline


def _check_sc_spend(
    deadline_monotonic: float | None = None,
    cancel: threading.Event | None = None,
) -> tuple[float | None, threading.Event | None]:
    if _sc_spend_stopped(deadline_monotonic, cancel):
        raise TimeoutError(_SC_STOPPED_MSG)
    eff_deadline, cancels = _effective_spend_limit(deadline_monotonic, cancel)
    eff_cancel = cancel if cancel is not None else (cancels[0] if cancels else None)
    return eff_deadline, eff_cancel


def classify_run_failure(detail: str) -> str:
    """Map Reddit auth and anti-bot responses that do not carry HTTP status."""
    text = detail.lower()
    if any(marker in text for marker in ("interstitial", "blocked by reddit", "too many requests")):
        return health.RATE_LIMITED
    if any(marker in text for marker in ("login required", "invalid token", "expired token")):
        return health.AUTH_FAILED
    return http.classify_failure(message=detail)


def _extract_core_subject(topic: str) -> str:
    """Extract core subject from verbose query.

    Strips meta/research words to keep only the core product/concept name.
    """
    return _query_extract(topic, noise=NOISE_WORDS)


def expand_reddit_queries(topic: str, depth: str) -> List[str]:
    """Generate multiple Reddit search queries from a topic.

    Uses local logic (no LLM call needed):
    1. Extract core subject (strip noise words)
    2. Include original topic if different from core
    3. For default/deep: add casual/review variant
    4. For deep: add problem/issues variant

    Returns 1-4 query strings depending on depth.
    """
    core = _extract_core_subject(topic)
    queries = [core]

    # Broader variant: include more context from original topic
    original_clean = topic.strip().rstrip('?!.')
    if core.lower() != original_clean.lower() and len(original_clean.split()) <= 8:
        queries.append(original_clean)

    qtype = infer_query_intent(topic)

    # Product queries: always include review-oriented variant to bias toward
    # review communities instead of keyword-matching unrelated subreddits.
    if qtype == "product":
        queries.append(f"{core} review OR recommendation OR best")

    # Comparison queries: include head-to-head discussion variant.
    if qtype == "comparison":
        queries.append(f"{core} worth it OR vs OR compared")

    # Opinion/review variants for default/deep depth.
    if depth in ("default", "deep") and qtype in ("product", "opinion"):
        queries.append(f"{core} worth it OR thoughts OR review")

    # Problem/bug variants are useful for tool workflows, not generic news.
    if depth == "deep" and qtype in ("product", "opinion", "how_to"):
        queries.append(f"{core} issues OR problems OR bug OR broken")

    return queries


def _parse_date(value) -> Optional[str]:
    """Convert Unix timestamp or ISO-8601 string to YYYY-MM-DD.

    Global search returns ``created_at`` as an ISO string
    (e.g. "2018-05-03T01:09:17.620000+0000"); subreddit search returns
    ``created_utc`` as a Unix timestamp. dates.parse_date() handles both,
    plus edge cases like Z suffix and +0000 (no colon) offset.

    Falsy inputs (None, "", 0) return None, matching the original behavior
    where a Unix timestamp of 0 meant "no date" rather than epoch 0.
    """
    if not value or isinstance(value, bool):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    try:
        dt = dates.parse_date(str(value))
    except (ValueError, TypeError, OSError, OverflowError):
        return None
    return dt.strftime("%Y-%m-%d") if dt else None


def _extract_subreddit_name(value: Any) -> str:
    """Extract subreddit name from string or API object dict."""
    if isinstance(value, dict):
        for key in ("name", "display_name"):
            text = _coerce_text(value.get(key)).strip()
            if text:
                return text
        return ""
    return _coerce_text(value).strip()


def _extract_score(post: Dict[str, Any]) -> int:
    """Extract post score from either API schema.

    Global search uses ``votes``; subreddit search uses ``ups``/``score``.
    """
    return _first_int(post.get("ups"), post.get("score"), post.get("votes"), default=0)


def _extract_date(post: Dict[str, Any]) -> Optional[str]:
    """Extract date from either API schema.

    Global search uses ``created_at`` (ISO); subreddit search uses ``created_utc`` (Unix).
    """
    for key in ("created_utc", "created_at", "created_at_iso"):
        parsed = _parse_date(post.get(key))
        if parsed is not None:
            return parsed
    return None


def _normalize_reddit_id(raw_id: str) -> str:
    """Strip Reddit fullname prefix (t3_) for consistent dedup."""
    s = _coerce_text(raw_id)
    return s[3:] if s.startswith("t3_") else s


def _total_engagement(item: Dict[str, Any]) -> int:
    """Combined engagement score: upvotes + comment count.

    Used for selecting which threads to enrich with comments.
    Threads with lots of comments are high-value even if upvote score is low.
    """
    eng = item.get("engagement")
    if not isinstance(eng, dict):
        return 0
    score = _coerce_int(eng.get("score"), default=0)
    num_comments = _coerce_int(eng.get("num_comments"), default=0)
    return score + num_comments


def _relevance_rank_key(item: Dict[str, Any]) -> float:
    """Rank by relevance first, with a bounded engagement bonus as tiebreaker.

    The log-scaled bonus is capped at 0.25 so it orders similarly-relevant posts
    by discussion volume but is too small to lift an off-topic post (relevance
    ~0) above an on-topic one (relevance >= RELEVANCE_FLOOR).
    """
    rel = item.get("relevance") or 0.0
    eng_bonus = min(0.25, math.log10(max(0, _total_engagement(item)) + 1) / 20.0)
    return rel + eng_bonus


def _normalize_post(post: Dict[str, Any], idx: int, source_label: str = "global", query: str = "") -> Dict[str, Any]:
    """Normalize a Reddit post (Apify-mapped) to our internal format.

    Handles both the global-search schema (``votes``, ``created_at``,
    ``subreddit`` as dict) and the subreddit-search schema (``ups``/``score``,
    ``created_utc``, ``subreddit`` as string).
    """
    raw_permalink = post.get("permalink")
    permalink = raw_permalink if isinstance(raw_permalink, str) else ""
    raw_url = post.get("url")
    url = f"https://www.reddit.com{permalink}" if permalink else (raw_url if isinstance(raw_url, str) else "")

    # Ensure URL looks like a Reddit thread
    if url and "reddit.com" not in url:
        url = ""

    title = _coerce_text(post.get("title")).strip()
    selftext = _coerce_text(post.get("selftext"))

    # Score the title first, then let the body provide limited support.
    # This keeps long selftexts from overpowering the visible topic signal.
    relevance = _compute_post_relevance(query, title, selftext) if query else 0.7

    return {
        "id": f"R{idx}",
        "reddit_id": _normalize_reddit_id(post.get("id", "")),
        "title": title,
        "url": url,
        "subreddit": _extract_subreddit_name(post.get("subreddit", "")),
        "date": _extract_date(post),
        "engagement": {
            "score": _extract_score(post),
            "num_comments": _coerce_int(post.get("num_comments"), default=0),
            "upvote_ratio": _coerce_float(post.get("upvote_ratio")),
        },
        "relevance": relevance,
        "why_relevant": f"Reddit {source_label} search",
        "selftext": selftext[:500],
    }


def _compute_post_relevance(query: str, title: str, selftext: str) -> float:
    """Compute Reddit relevance with title-first weighting.

    Title should carry most of the weight because it is the visible summary the
    user sees. Selftext can lift a marginal match, but it should not rescue a
    weak or ambiguous title into the top ranks.
    """
    title_score = token_overlap_relevance(query, title)
    if not selftext.strip():
        return title_score

    body_score = token_overlap_relevance(query, selftext)
    support_score = max(title_score, body_score)
    return round(0.75 * title_score + 0.25 * support_score, 2)


def _dedupe_posts(posts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Deduplicate posts by reddit_id, keeping first occurrence."""
    seen_ids = set()
    seen_urls = set()
    unique = []
    for post in posts:
        rid = post.get("reddit_id", "")
        url = post.get("url", "")
        if rid and rid in seen_ids:
            continue
        if url and url in seen_urls:
            continue
        if rid:
            seen_ids.add(rid)
        if url:
            seen_urls.add(url)
        unique.append(post)
    return unique


def _days_to_reddit_bucket(days: float) -> str:
    """Map a day count onto the smallest Reddit rolling bucket that covers it.

    Adds one day of slack so calendar windows that cross a day boundary still
    fit inside Reddit's rolling ``t=`` buckets (a yesterday→today request needs
    ``week``, not ``day``).
    """
    covered = days + 1
    if covered <= 1:
        return "day"
    if covered <= 7:
        return "week"
    if covered <= 31:
        return "month"
    if covered <= 366:
        return "year"
    return "all"


def _window_to_time_filter(from_date: str, to_date: str) -> str:
    """Map a requested YYYY-MM-DD window onto Reddit's coarse `t` param.

    Reddit's ``t=day|week|month`` buckets are rolling windows ending *now*, not
    calendar spans and not anchored to ``to_date``. Coverage therefore needs:

    1. Span — a yesterday→today request needs more than rolling ``t=day``.
    2. Historical reach — a one-day request ending two weeks ago still needs a
       bucket that reaches ``from_date``; span-alone would pick ``week`` and
       the API would omit the entire requested range.

    Take the wider of the two, independently of retrieval depth.
    Phase 5 still trims to ``from_date``/``to_date``. Falls back to ``month``
    if the dates don't parse.
    """
    try:
        start = date.fromisoformat(from_date)
        end = date.fromisoformat(to_date)
    except (ValueError, TypeError):
        return "month"
    span_days = max(0, (end - start).days)
    # Age of from_date relative to "today" — Reddit always anchors to now.
    age_days = max(0, (datetime.now(timezone.utc).date() - start).days)
    return _days_to_reddit_bucket(max(span_days, age_days))


def _apify_post(post: Dict[str, Any]) -> Dict[str, Any]:
    """Map an Apify reddit-scraper post onto the fields ``_normalize_post`` reads."""
    return {
        "id": post.get("id", ""),
        "title": post.get("title"),
        "selftext": post.get("selfText") or post.get("selftext") or "",
        "url": post.get("permalink") or post.get("url") or "",
        "subreddit": post.get("subreddit", ""),
        "score": post.get("score"),
        "num_comments": post.get("numComments"),
        "upvote_ratio": post.get("upvoteRatio") or None,
        "created_at": post.get("createdAt"),
    }


def _top_comments(raw_comments: List[Dict[str, Any]]) -> tuple[List[Dict[str, Any]], List[str]]:
    """Shape a post's raw comments into ``top_comments`` and ``comment_insights``."""
    top_comments = []
    insights = []
    for c in raw_comments[:10]:
        # The scraper keeps Reddit's HTML indentation; collapse it to plain text.
        body = " ".join(_coerce_text(c.get("body")).split())
        if not body or body in ("[deleted]", "[removed]"):
            continue
        score = _first_int(c.get("ups"), c.get("score"), default=0)
        author = _coerce_text(c.get("author")) or "[deleted]"
        if author == "AutoModerator" or author.endswith("-mod-bot"):
            continue
        raw_permalink = c.get("permalink")
        permalink = raw_permalink if isinstance(raw_permalink, str) else ""
        comment_url = permalink if permalink.startswith("http") else (
            f"https://reddit.com{permalink}" if permalink else ""
        )
        is_submitter = c.get("isSubmitter", c.get("is_submitter"))
        top_comments.append({
            "score": score,
            "date": _parse_date(c.get("createdAt") or c.get("created_utc")),
            "author": author,
            "excerpt": snippet.cut_quote(body),
            "url": comment_url,
            # The thread's own poster, when the payload says so.
            **({"is_uploader": is_submitter} if isinstance(is_submitter, bool) else {}),
        })
        if len(body) >= 30 and author not in ("[deleted]", "[removed]"):
            insight = body[:150]
            if len(body) > 150:
                for i, char in enumerate(insight):
                    if char in '.!?' and i > 50:
                        insight = insight[:i+1]
                        break
                else:
                    insight = insight.rstrip() + "..."
            insights.append(insight)
    top_comments.sort(key=lambda c: _coerce_int(c.get("score"), default=0), reverse=True)
    return top_comments[:10], insights[:10]


def _rank_items(all_items: List[Dict[str, Any]], from_date: str, to_date: str) -> List[Dict[str, Any]]:
    """Dedupe, keep the window, drop the off-topic tail, and rank by relevance."""
    all_items = _dedupe_posts(all_items)
    in_range = [
        item for item in all_items
        if item["date"] is None or from_date <= item["date"] <= to_date
    ]
    if len(in_range) < len(all_items):
        _log(f"Filtered {len(all_items) - len(in_range)} posts outside date range")
    all_items = in_range

    # Drop the off-topic tail when enough on-topic posts remain. When too few clear
    # the soft floor, still strip zero-overlap posts (relevance exactly 0 = no
    # title/body token match at all, never on-topic) whenever anything relevant
    # remains, so viral high-upvote junk can't fill the section. Then rank by
    # relevance with a bounded engagement bonus (see RELEVANCE_FLOOR note above).
    before = len(all_items)
    on_topic = [it for it in all_items if (it.get("relevance") or 0) >= RELEVANCE_FLOOR]
    if len(on_topic) >= MIN_ON_TOPIC:
        all_items = on_topic
    else:
        nonzero = [it for it in all_items if (it.get("relevance") or 0) > 0]
        if nonzero:
            all_items = nonzero
    if len(all_items) < before:
        _log(f"Relevance floor dropped {before - len(all_items)} off-topic posts")
    all_items.sort(key=_relevance_rank_key, reverse=True)
    for i, item in enumerate(all_items):
        item["id"] = f"R{i+1}"
    return all_items


def search_and_enrich(
    topic: str,
    from_date: str,
    to_date: str,
    depth: str = "default",
    subreddits: List[str] | None = None,
    *,
    deadline_monotonic: float | None = None,
    cancel: threading.Event | None = None,
) -> Dict[str, Any]:
    """Search Reddit and fetch top comments in one DeepSpace Apify run.

    Runs the expanded topic queries plus a search inside each pre-resolved
    subreddit, sorted by relevance and limited to posts since ``from_date``.

    Returns:
        Dict with 'items' list. Items include top_comments and comment_insights.
    """
    spend_ctx = (
        sc_spend_until(deadline=deadline_monotonic, cancel=cancel)
        if (deadline_monotonic is not None or cancel is not None)
        else contextlib.nullcontext()
    )
    with spend_ctx:
        eff_deadline, _ = _check_sc_spend()
        config = DEPTH_CONFIG.get(depth, DEPTH_CONFIG["default"])
        intent = infer_query_intent(topic)
        queries = expand_reddit_queries(topic, depth)[:config["searches"]]
        core = _extract_core_subject(topic)
        timeframe = _window_to_time_filter(from_date, to_date)
        sub_urls = [
            f"https://www.reddit.com/r/{sub}/search/?q={quote_plus(core)}&restrict_sr=1&sort=relevance&t={timeframe}"
            for sub in (subreddits or [])[:config["subreddit_searches"]]
        ]
        actor_input: Dict[str, Any] = {
            "searchQueries": queries,
            # Product/comparison queries: sort=top surfaces high-engagement posts
            # from relevant communities instead of keyword-matched noise.
            "sort": "top" if intent in ("product", "comparison") else "relevance",
            "timeFilter": timeframe,
            "postedAfter": from_date,
            "maxPostsPerSource": config["posts_per_search"],
            "includeComments": True,
            "maxCommentsPerPost": config["comments_per_post"],
            "commentDepth": 1,
            "commentSort": "top",
            "includeNsfw": False,
        }
        if sub_urls:
            actor_input["urls"] = sub_urls
        sources = len(queries) + len(sub_urls)
        max_posts = sources * config["posts_per_search"]
        _log(f"Searching Reddit via DeepSpace: {queries} + {len(sub_urls)} subreddits")
        _mark_sc_paid_started()
        try:
            raw = deepspace.run_actor(
                APIFY_ACTOR, actor_input,
                max_items=max_posts * (1 + config["comments_per_post"]),
                max_charge_usd=0.5,
                deadline_monotonic=eff_deadline,
            )
        except TimeoutError:
            raise TimeoutError(_SC_STOPPED_MSG) from None

        comments_by_post: Dict[str, List[Dict[str, Any]]] = {}
        for c in raw:
            if c.get("type") == "comment":
                comments_by_post.setdefault(_normalize_reddit_id(c.get("postId", "")), []).append(c)
        all_items = []
        for post in (p for p in raw if p.get("type") == "post"):
            item = _normalize_post(_apify_post(post), len(all_items) + 1, "search", query=core)
            comments = comments_by_post.get(item["reddit_id"])
            if comments:
                item["top_comments"], item["comment_insights"] = _top_comments(comments)
            all_items.append(item)
        all_items = _rank_items(all_items, from_date, to_date)
        _log(f"Final: {len(all_items)} Reddit posts")
        return {"items": all_items}


# Run-scoped memo for the paid DeepSpace Reddit call (R9). All subquery
# streams share the raw topic, and the thin-source retry repeats it, so without
# this one run could pay for the same query five times. Concurrent callers for
# one key wait on the first call; results AND failures are kept until the
# per-command reset, so a failed backfill is never retried within the run.
_SC_MEMO: Dict[tuple, tuple] = {}
_SC_INFLIGHT: Dict[tuple, threading.Event] = {}
_SC_MEMO_LOCK = threading.Lock()


def reset_scrapecreators_memo() -> None:
    """Forget memoized DeepSpace Reddit calls. Called once per command, and by tests."""
    with _SC_MEMO_LOCK:
        _SC_MEMO.clear()
        _SC_INFLIGHT.clear()


def _sc_memo_outcome(entry: tuple, replay_failures: bool = True) -> Dict[str, Any]:
    ok, value, failures = entry
    if replay_failures:
        # search_and_enrich swallows DeepSpace errors into the
        # caller's failure sink; a later caller must see them too, or an
        # empty cached result reads as a clean no-results.
        for failure in failures:
            http._record_failure(failure)
    if not ok:
        raise value
    # Each caller gets its own copy so one stream cannot mutate another's items.
    return copy.deepcopy(value)


def search_and_enrich_memo(
    topic: str,
    from_date: str,
    to_date: str,
    depth: str = "default",
    subreddits: List[str] | None = None,
    *,
    deadline_monotonic: float | None = None,
    cancel: threading.Event | None = None,
) -> Dict[str, Any]:
    """:func:`search_and_enrich`, at most once per key per command.

    Keyed by query, date window, depth, and sorted subreddits.
    """
    spend_ctx = (
        sc_spend_until(deadline=deadline_monotonic, cancel=cancel)
        if (deadline_monotonic is not None or cancel is not None)
        else contextlib.nullcontext()
    )
    with spend_ctx:
        eff_deadline, cancels = _effective_spend_limit()
        key = (topic, from_date, to_date, depth, tuple(sorted(subreddits or ())))
        while True:
            with _SC_MEMO_LOCK:
                entry = _SC_MEMO.get(key)
                if entry is None:
                    if _sc_spend_stopped():
                        raise TimeoutError(_SC_STOPPED_MSG)
                    gate = _SC_INFLIGHT.get(key)
                    owner = gate is None
                    if owner:
                        gate = threading.Event()
                        _SC_INFLIGHT[key] = gate
            if entry is not None:
                return _sc_memo_outcome(entry)
            if owner:
                break
            if eff_deadline is None and not cancels:
                gate.wait()
            else:
                while not gate.wait(timeout=0.1):
                    _check_sc_spend()
            # Loop: read the owner's cached outcome, or re-elect if it was
            # interrupted before caching one (e.g. KeyboardInterrupt or cancel).
        paid_flag = [False]
        paid_token = _sc_paid_started.set(paid_flag)
        cancelled_before_spend = False
        try:
            with http.tee_failures() as recorded:
                try:
                    result = search_and_enrich(
                        topic, from_date, to_date, depth=depth, subreddits=subreddits,
                    )
                    outcome = (True, result)
                except TimeoutError as exc:
                    if not paid_flag[0]:
                        cancelled_before_spend = True
                    outcome = (False, exc)
                except Exception as exc:
                    if _sc_spend_stopped() and not paid_flag[0]:
                        cancelled_before_spend = True
                    outcome = (False, exc)
            entry = (*outcome, list(recorded))
            if not cancelled_before_spend:
                with _SC_MEMO_LOCK:
                    _SC_MEMO[key] = entry
        finally:
            _sc_paid_started.reset(paid_token)
            with _SC_MEMO_LOCK:
                _SC_INFLIGHT.pop(key, None)
            gate.set()
        # The owner's failures already reached its own sink through tee_failures.
        return _sc_memo_outcome(entry, replay_failures=False)


def parse_reddit_response(response: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Parse a Reddit search response to item list.

    Parse raw Reddit search output into the generic item shape.
    """
    if not isinstance(response, dict):
        return []
    return _as_dict_list(response.get("items"))
