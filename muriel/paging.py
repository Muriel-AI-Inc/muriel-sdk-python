"""One request per call, and how to ask for the next one.

The REST API returns at most MAX_RECORDS (10,000) records per request and
charges 1 credit per request, so every data function here makes exactly ONE
request: a call can never cost more than 1 credit or return more than 10,000
records. To go further, loop -- each page is another request, another credit:

    page = get_lead()                    # up to 10,000 records, 1 credit
    while page.has_more:
        page = page.next()               # the next 10,000, 1 credit

or, without keeping the page object around, pass ``cursor=page.next_cursor``
back to the same function with the same arguments.

What a function returns is a ``Page``: a plain list of records (so existing
code that iterates or indexes it keeps working) with ``has_more``,
``next_cursor`` and, where the API knows it, ``total`` attached.

A rate-limited request (60 a minute per key) is retried after a pause.
"""
import functools
import time
import warnings
from typing import Any, Callable, Dict, List, Optional

from .client import MurielClient
from .exceptions import MurielRateLimitError, MurielValidationError
from .utils import extract_records

MAX_RECORDS = 10_000       # per request, and so per call
PAGE_SIZE = MAX_RECORDS    # kept for older imports
RATE_LIMIT_WAIT = 20       # seconds; what the API's Retry-After says
RATE_LIMIT_TRIES = 6
_OFFSET = "offset:"        # cursors for routes the API pages by offset

LOOP_HINT = ("page = <the same call>\n"
             "while page.has_more:\n"
             "    page = page.next()   # 1 credit per page")


class Page(list):
    """Up to 10,000 records from one request, and where the next page starts.

    A list, so ``for r in page``, ``len(page)`` and ``page[0]`` work as before.

    Attributes:
        has_more: whether another page follows.
        next_cursor: pass back as ``cursor=`` (with the same arguments) to get
            the next page; None on the last page.
        total: how many records match in all, when the API reports it (state
            and system queries); None for the nationwide feeds.
    """

    def __init__(self, records: List[Dict[str, Any]] = (), *, has_more: bool = False,
                 next_cursor: Optional[str] = None, total: Optional[int] = None):
        super().__init__(records)
        self.has_more = bool(has_more and next_cursor)
        self.next_cursor = next_cursor if self.has_more else None
        self.total = total
        self._fetch_next: Optional[Callable[[str], "Page"]] = None

    def next(self) -> "Page":
        """The next page: one more request, 1 credit. An empty Page at the end."""
        if not self.has_more or self._fetch_next is None:
            return Page()
        return self._fetch_next(self.next_cursor)


def pageable(fn: Callable[..., Page]) -> Callable[..., Page]:
    """Let the Page a function returns fetch its own next page, by calling the
    function again with the same arguments and ``cursor=`` the next cursor."""
    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Page:
        page = fn(*args, **kwargs)
        if isinstance(page, Page):
            page._fetch_next = lambda cur: wrapper(*args, **{**kwargs, "cursor": cur})
        return page
    return wrapper


def check_limit(limit: Optional[int]) -> int:
    """At most MAX_RECORDS. None used to mean "every record"; it now means one
    full page, with a warning that says how to loop."""
    if limit is None:
        warnings.warn(
            "limit=None no longer fetches every record. One call returns at most "
            f"{MAX_RECORDS:,} records (one request, 1 credit); for more, loop:\n"
            + LOOP_HINT, UserWarning, stacklevel=3)
        return MAX_RECORDS
    limit = int(limit)
    if limit < 1:
        raise MurielValidationError("limit must be at least 1.")
    if limit > MAX_RECORDS:
        raise MurielValidationError(
            f"limit can be at most {MAX_RECORDS:,}: one call is one request (1 credit) "
            f"and returns up to {MAX_RECORDS:,} records. For more, loop:\n" + LOOP_HINT)
    return limit


def _get(client: MurielClient, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
    for attempt in range(RATE_LIMIT_TRIES):
        try:
            return client.get(endpoint, params=params)
        except MurielRateLimitError as err:
            if attempt == RATE_LIMIT_TRIES - 1:
                raise
            time.sleep(RATE_LIMIT_WAIT if err.retry_after is None
                       else min(err.retry_after, RATE_LIMIT_WAIT * 3))
    raise AssertionError("unreachable")


def fetch_page(client: MurielClient, endpoint: str, params: Dict[str, Any],
               limit: int, cursor: Optional[str] = None) -> Page:
    """One request: up to `limit` records, starting at `cursor` if given.

    Two kinds of route, one kind of cursor. The nationwide feeds and
    /records/group return the API's own ``next_cursor``. State, system and
    address queries page by offset; for those the cursor is ``offset:<n>``,
    made here, so callers never need to know which is which.
    """
    q = {**params, "limit": limit}
    if cursor:
        if cursor.startswith(_OFFSET):
            q["offset"] = int(cursor[len(_OFFSET):])
        else:
            q.pop("offset", None)
            q["cursor"] = cursor
    response = _get(client, endpoint, q)
    records = extract_records(response)
    pag = (response.get("pagination") or {}) if isinstance(response, dict) else {}
    has_more = bool(pag.get("has_more"))
    if "next_cursor" in pag:                       # a cursor route
        nxt, total = pag.get("next_cursor"), None
    else:                                          # an offset route
        nxt = f"{_OFFSET}{int(q.get('offset') or 0) + len(records)}" if has_more else None
        total = (response.get("total_available", response.get("total_records"))
                 if isinstance(response, dict) else None)
    if pag.get("offset_limit_reached"):
        warnings.warn(
            f"Reached the API's paging limit for this query ({pag.get('max_offset', 0):,} "
            "records deep). Narrow it with start_date/end_date or an analyte, or ask for "
            "one system with pwsid=, which pages through its whole record.", stacklevel=3)
    return Page(records, has_more=has_more, next_cursor=nxt, total=total)
