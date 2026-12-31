"""Exceedances: results above a federal limit, and bacteria positives.

``get_exceedances`` returns only the results that matter for compliance
screening: a result above its federal MCL, a lead or copper tap above the
action level, or a total coliform or E. coli positive. Every record carries an
``exceedance`` dict naming the standard, its limit and how far over it is::

    page = get_exceedances(state="MS", type="bacteria", added_since="2026-12-01")
    for r in page:
        print(r["system_name"], r["result_analyte_name"], r["exceedance"]["type"])

One call is one request: up to 10,000 records for 1 credit. Loop with
``page.next()`` for more.

A single result above a limit is not by itself a violation. Most MCLs are
judged on a running annual average, lead and copper on the 90th percentile of
a round of tap samples, and a coliform positive triggers repeat sampling. The
state primacy agency decides violations.
"""

from typing import Any, Dict, Iterable, Optional, Union

from ..client import MurielClient
from ..exceptions import MurielValidationError
from ..paging import MAX_RECORDS, Page, check_limit, fetch_page, pageable
from ..utils import add_added_params, added_param

EXCEEDANCE_TYPES = ("mcl", "action_level", "bacteria", "e_coli")


def _types(value: Union[None, str, Iterable[str]]) -> Optional[str]:
    if value is None or value == "":
        return None
    items = [value] if isinstance(value, str) else list(value)
    out = []
    for item in items:
        for t in str(item).split(","):
            t = t.strip().lower()
            if not t:
                continue
            if t not in EXCEEDANCE_TYPES:
                raise MurielValidationError(
                    f"type must be one of {', '.join(EXCEEDANCE_TYPES)}, got {t!r}.")
            out.append(t)
    return ",".join(dict.fromkeys(out)) or None


@pageable
def get_exceedances(
    state: Optional[str] = None,
    pwsid: Optional[str] = None,
    type: Union[None, str, Iterable[str]] = None,
    contaminant: Optional[str] = None,
    start_date: Any = None,
    end_date: Any = None,
    added_since: Any = None,
    added_until: Any = None,
    limit: Optional[int] = MAX_RECORDS,
    era: Optional[str] = None,
    sort: str = "recent",
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    cursor: Optional[str] = None,
) -> Page:
    """
    Get results above a federal limit: MCL exceedances, lead and copper above
    the action level, and total coliform or E. coli positives.

    Args:
        state: Two-letter state code, e.g. "TX". Leave out for every state.
        pwsid: One water system, e.g. "IL0316000".
        type: "mcl", "action_level", "bacteria" (coliform and E. coli
            positives) or "e_coli". A list, or a comma-separated string, for
            several. Leave out for all of them.
        contaminant: An analyte name as the state publishes it ("NITRATE") or
            a standard's name ("Lead", "Arsenic").
        start_date: Only results collected on or after this day ("YYYY-MM-DD"
            or a date).
        end_date: Only results collected on or before this day.
        added_since: Only results the state first published on or after this
            day, by ``date_added``: the cheap way to poll for new exceedances.
        added_until: Only results first published on or before this day.
        limit: Records to return, up to 10,000 (the default). One call is one
            request and 1 credit, whatever the limit.
        era: "recent" (default: the window states currently publish) or "all"
            (include the historical archive).
        sort: "recent" (the default: the newest sample collection date first)
            or "oldest".
        api_key: Your Muriel API key.
        base_url: Override base API URL.
        cursor: ``next_cursor`` from the previous page, to continue from it.

    Returns:
        A Page (a list) of records, the most recent sample collection date
        first unless ``sort="oldest"``; ``.has_more`` and ``.next()`` for more.
        Each record has an ``exceedance`` dict:

        - ``type``: "mcl", "action_level", "coliform_positive" or "e_coli_positive"
        - ``standard``, ``basis``: the federal standard and what kind it is
        - ``limit``, ``limit_unit``: the limit as the standard states it
        - ``limit_mgl``: the limit in mg/L, for mass concentrations
        - ``times_limit``: the result divided by the limit (None for positives)
        - ``acute``: whether the standard is acute (nitrate, E. coli)

        A single result above a limit is not by itself a violation; the state
        primacy agency decides violations.

    Example:
        >>> # New E. coli positives in Texas since 1 December
        >>> hits = get_exceedances(state="TX", type="e_coli", added_since="2026-12-01")

        >>> # Every MCL exceedance on record for one system
        >>> hits = get_exceedances(pwsid="IL0316000", type="mcl", era="all")
    """
    params: Dict[str, Any] = {}
    if state:
        st = str(state).strip().upper()
        if len(st) != 2:
            raise MurielValidationError("state must be a two-letter code, e.g. 'TX'.")
        params["state"] = st
    if pwsid:
        params["pwsid"] = str(pwsid).strip().upper()
    t = _types(type)
    if t:
        params["type"] = t
    if contaminant:
        params["contaminant"] = contaminant
    start = added_param(start_date, "start_date")
    end = added_param(end_date, "end_date")
    if start:
        params["start_date"] = start
    if end:
        params["end_date"] = end
    add_added_params(params, added_since, added_until)
    if era:
        if era not in ("recent", "all"):
            raise MurielValidationError("era must be 'recent' or 'all'.")
        params["era"] = era
    if sort not in ("recent", "oldest"):
        raise MurielValidationError("sort must be 'recent' or 'oldest'.")
    params["sort"] = sort

    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url
    with MurielClient(**client_kwargs) as client:
        return fetch_page(client, "/api/v1/records/exceedances", params,
                          check_limit(limit), cursor)
