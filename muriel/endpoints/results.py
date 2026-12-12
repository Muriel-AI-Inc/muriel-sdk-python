"""Water quality sample results endpoints."""

from typing import Optional, Dict, Any

from ..client import MurielClient
from ..exceptions import MurielValidationError
from ..paging import Page, check_limit, fetch_page, pageable
from ..utils import (
    add_added_params,
    build_sort_param,
    resolve_analyte,
    resolve_limit,
)

# Distinguishes limit=None (now: one full page, with a warning) from limit left
# out (the default).
_DEFAULT = object()


def _append_filter_params(
    params: Dict[str, Any],
    *,
    analyte_name: Optional[str],
    detections_only: bool,
    geocoded_only: bool,
    min_concentration: Optional[float],
    exclude_censored: bool,
    presence_indicator: Optional[str],
    offset: int,
) -> None:
    if analyte_name:
        params["result_analyte_name"] = analyte_name
    if detections_only:
        params["detections_only"] = True
    if geocoded_only:
        params["geocoded_only"] = True
    if min_concentration is not None:
        params["min_concentration"] = min_concentration
    if exclude_censored:
        params["exclude_censored"] = True
    if presence_indicator is not None:
        params["presence_indicator"] = presence_indicator
    if offset:
        params["offset"] = offset


@pageable
def get_results(
    pwsid: Optional[str] = None,
    address: Optional[str] = None,
    state: Optional[str] = None,
    analyte: Optional[str] = None,
    result_analyte_name: Optional[str] = None,
    analyte_group: Optional[str] = None,
    api_key: Optional[str] = None,
    num: Optional[int] = None,
    limit: Any = _DEFAULT,
    latest: bool = True,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    added_since: Any = None,
    added_until: Any = None,
    radius_miles: float = 10.0,
    geocoded_only: bool = False,
    detections_only: bool = False,
    cas_number: Optional[str] = None,
    min_concentration: Optional[float] = None,
    exclude_censored: bool = False,
    presence_indicator: Optional[str] = None,
    offset: int = 0,
    base_url: Optional[str] = None,
    era: Optional[str] = None,
    cursor: Optional[str] = None,
    **extra_params: Any,
) -> Page:
    """
    Query water quality sample results.

    Accepts ``analyte`` or ``result_analyte_name`` (synonyms) and ``num`` or
    ``limit`` for the number of records: left out, 10; at most 10,000.

    ONE REQUEST, 1 CREDIT, whatever the limit. The result is a ``Page`` (a list
    of records) with ``has_more`` and ``next_cursor``; for more, loop::

        page = get_results(state="IL", analyte="Lead", limit=10_000)
        while page.has_more:
            page = page.next()        # the next 10,000, 1 credit

    or pass ``cursor=page.next_cursor`` with the same arguments. A single
    system (``pwsid``) pages through its whole record; a state query goes
    100,000 records deep (narrow it with dates or an analyte to go further);
    an address query is one page.

    ``era``: ``"all"`` includes the historical archive, ``"recent"`` is the
    window states currently publish. Left unset, the server decides: history
    for a system, state or address; the current window for an analyte group.

    ``start_date``/``end_date`` filter on when the sample was collected.
    ``added_since``/``added_until`` (``"YYYY-MM-DD"`` or a ``date``) filter on
    ``date_added``, the day the state first published the result -- the way to
    ask "what is new since I last looked"::

        new = get_results(state="GA", added_since="2026-12-01", limit=10_000)

    Results the state had published before Muriel began watching it have no
    ``date_added`` and are left out by these two filters.
    """
    if cas_number:
        raise MurielValidationError(
            "cas_number filtering is not available: results do not carry CAS "
            "numbers. Filter by analyte name (analyte=...) instead.")
    if era is not None and era not in ("all", "recent"):
        raise MurielValidationError('era must be "all" or "recent".')
    # Left out: the default (num, else 10). None: one full page, with a warning.
    want = check_limit(resolve_limit(num=num, limit=None) if limit is _DEFAULT else limit)
    analyte_name = resolve_analyte(analyte, result_analyte_name)
    sort_value = build_sort_param(latest)
    added: Dict[str, Any] = {}
    add_added_params(added, added_since, added_until)

    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    with MurielClient(**client_kwargs) as client:
        params: Dict[str, Any] = {}
        if sort_value:
            params["sort"] = sort_value

        _append_filter_params(
            params,
            analyte_name=analyte_name,
            detections_only=detections_only,
            geocoded_only=geocoded_only,
            min_concentration=min_concentration,
            exclude_censored=exclude_censored,
            presence_indicator=presence_indicator,
            offset=offset,
        )
        params.update(extra_params)

        if era:
            params["era"] = era

        # The server filters by analyte group on every route, so a page is a
        # full page (filtering client-side used to return short, unpageable
        # pages for a state + group query).
        if address:
            endpoint = "/api/v1/records/address"
            params["address"] = address
            params["radius_miles"] = radius_miles
            if analyte_group:
                params["analyte_group"] = analyte_group
        elif pwsid:
            endpoint = f"/api/v1/records/system/{pwsid.strip().upper()}"
            if analyte_group:
                params["analyte_group"] = analyte_group
        elif state:
            endpoint = f"/api/v1/records/state/{state.strip().upper()}"
            if analyte_group:
                params["analyte_group"] = analyte_group
        elif analyte_group:
            endpoint = f"/api/v1/records/group/{analyte_group}"
        else:
            raise MurielValidationError(
                "Give at least one of: pwsid, address, state, or analyte_group."
            )

        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date
        params.update(added)

        return fetch_page(client, endpoint, params, want, cursor)
