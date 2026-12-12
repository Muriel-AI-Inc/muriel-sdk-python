"""Convenience functions for common contaminant queries.

Each feed makes ONE request: up to 10,000 of the newest matching records
(``limit``, default 10,000) for 1 credit. It returns a ``Page`` -- a list of
records with ``has_more`` and ``next_cursor`` -- so a bigger pull is a loop,
one credit a page::

    page = get_lead()
    while page.has_more:
        page = page.next()

Narrow a feed (era, detections_only, min_concentration, geocoded_only) to get
what you need in fewer pages. ``added_since`` keeps only results the state first
published on or after a day (``date_added``): the cheap way to poll for what is
new. ``get_latest`` returns the newest ``limit``
results (default 10) across every contaminant and has no next page.
"""

from typing import Dict, Any, Optional

from ..client import MurielClient
from ..paging import MAX_RECORDS, Page, check_limit, fetch_page, pageable
from ..utils import add_added_params, extract_records


def get_latest(
    limit: int = 10,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
) -> Page:
    """
    Get the most recent water quality test results globally.

    Args:
        limit: Number of results to return (default: 10, max: 10,000). One
            request, 1 credit.
        api_key: Your Muriel API key
        base_url: Override base API URL

    Returns:
        A Page (a list) of the newest records. There is no next page: ask a
        feed (get_lead, get_pfas, ...) to page through one contaminant.

    Example:
        >>> records = get_latest(limit=50, api_key='YOUR_API_KEY')
    """
    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    with MurielClient(**client_kwargs) as client:
        response = client.get("/api/v1/records/latest",
                              params={"limit": check_limit(limit)})
        return Page(extract_records(response))


@pageable
def get_lead(
    limit: Optional[int] = MAX_RECORDS,
    detections_only: bool = False,
    min_concentration: Optional[float] = None,
    geocoded_only: bool = False,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    era: Optional[str] = None,
    cursor: Optional[str] = None,
    added_since: Any = None,
    added_until: Any = None,
) -> Page:
    """
    Get lead test results globally.

    Args:
        limit: Records to return, up to 10,000 (the default). One call is one
                request and 1 credit, whatever the limit.
        detections_only: Only return detected results (value > 0)
        min_concentration: Minimum concentration (e.g., 0.015 for EPA action level)
        geocoded_only: Only return records with coordinates
        api_key: Your Muriel API key
        base_url: Override base API URL
        era: "recent" (default: the window states currently publish) or "all"
             (include the historical archive)
        cursor: ``next_cursor`` from the previous page, to continue from it
        added_since: Only results the state first published on or after this
             day ("YYYY-MM-DD" or a date), by ``date_added``
        added_until: Only results first published on or before this day

    Returns:
        A Page (a list) of lead test records; ``.has_more`` and ``.next()`` for more

    Example:
        >>> # Get lead above EPA action level (15 ppb = 0.015 mg/L)
        >>> records = get_lead(min_concentration=0.015, api_key='YOUR_API_KEY')
    """
    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    with MurielClient(**client_kwargs) as client:
        params: Dict[str, Any] = {}
        if detections_only:
            params["detections_only"] = True
        if min_concentration is not None:
            params["min_concentration"] = min_concentration
        if geocoded_only:
            params["geocoded_only"] = True

        if era:
            params["era"] = era
        add_added_params(params, added_since, added_until)
        return fetch_page(client, "/api/v1/records/lead", params, check_limit(limit), cursor)


@pageable
def get_pfas(
    limit: Optional[int] = MAX_RECORDS,
    detections_only: bool = False,
    min_concentration: Optional[float] = None,
    result_analyte_name: Optional[str] = None,
    geocoded_only: bool = False,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    era: Optional[str] = None,
    cursor: Optional[str] = None,
    added_since: Any = None,
    added_until: Any = None,
) -> Page:
    """
    Get PFAS (forever chemicals) test results globally.

    Args:
        limit: Records to return, up to 10,000 (the default). One call is one
                request and 1 credit, whatever the limit.
        detections_only: Only return detected results (value > 0)
        min_concentration: Minimum concentration in mg/L (4 ppt is 0.000004)
        result_analyte_name: Filter by specific PFAS (e.g., 'PERFLUOROCTANOIC ACID (PFOA)')
        geocoded_only: Only return records with coordinates
        api_key: Your Muriel API key
        base_url: Override base API URL
        era: "recent" (default: the window states currently publish) or "all"
             (include the historical archive)
        cursor: ``next_cursor`` from the previous page, to continue from it
        added_since: Only results the state first published on or after this
             day ("YYYY-MM-DD" or a date), by ``date_added``
        added_until: Only results first published on or before this day

    Returns:
        A Page (a list) of PFAS test records; ``.has_more`` and ``.next()`` for more

    Example:
        >>> # PFAS at or above 4 ppt (0.004 ug/L = 0.000004 mg/L)
        >>> records = get_pfas(min_concentration=0.000004, api_key='YOUR_API_KEY')

        >>> # Get only PFOA tests
        >>> pfoa = get_pfas(result_analyte_name='PERFLUOROCTANOIC ACID (PFOA)', api_key='YOUR_API_KEY')
    """
    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    with MurielClient(**client_kwargs) as client:
        params: Dict[str, Any] = {}
        if detections_only:
            params["detections_only"] = True
        if min_concentration is not None:
            params["min_concentration"] = min_concentration
        if result_analyte_name:
            params["result_analyte_name"] = result_analyte_name
        if geocoded_only:
            params["geocoded_only"] = True

        if era:
            params["era"] = era
        add_added_params(params, added_since, added_until)
        return fetch_page(client, "/api/v1/records/pfas", params, check_limit(limit), cursor)


@pageable
def get_coliform(
    limit: Optional[int] = MAX_RECORDS,
    presence_indicator: Optional[str] = None,
    geocoded_only: bool = False,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    era: Optional[str] = None,
    cursor: Optional[str] = None,
    added_since: Any = None,
    added_until: Any = None,
) -> Page:
    """
    Get coliform (TCR) and E. coli test results globally.

    Args:
        limit: Records to return, up to 10,000 (the default). One call is one
                request and 1 credit, whatever the limit.
        presence_indicator: Filter by presence ('P' = detected, 'A' = not detected)
        geocoded_only: Only return records with coordinates
        api_key: Your Muriel API key
        base_url: Override base API URL
        era: "recent" (default: the window states currently publish) or "all"
             (include the historical archive)
        cursor: ``next_cursor`` from the previous page, to continue from it
        added_since: Only results the state first published on or after this
             day ("YYYY-MM-DD" or a date), by ``date_added``
        added_until: Only results first published on or before this day

    Returns:
        A Page (a list) of coliform and E. coli test records; ``.has_more`` and ``.next()`` for more

    Example:
        >>> # Get all coliform tests
        >>> records = get_coliform(limit=200, api_key='YOUR_API_KEY')

        >>> # Get only positive coliform detections
        >>> positive = get_coliform(presence_indicator='P', api_key='YOUR_API_KEY')
    """
    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    with MurielClient(**client_kwargs) as client:
        params: Dict[str, Any] = {}
        if presence_indicator:
            params["presence_indicator"] = presence_indicator
        if geocoded_only:
            params["geocoded_only"] = True

        if era:
            params["era"] = era
        add_added_params(params, added_since, added_until)
        return fetch_page(client, "/api/v1/records/coliform", params, check_limit(limit), cursor)


@pageable
def get_nitrate(
    limit: Optional[int] = MAX_RECORDS,
    detections_only: bool = False,
    min_concentration: Optional[float] = None,
    geocoded_only: bool = False,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    era: Optional[str] = None,
    cursor: Optional[str] = None,
    added_since: Any = None,
    added_until: Any = None,
) -> Page:
    """
    Get nitrate and nitrate-nitrite test results globally.

    Args:
        limit: Records to return, up to 10,000 (the default). One call is one
                request and 1 credit, whatever the limit.
        detections_only: Only return detected results (value > 0)
        min_concentration: Minimum concentration (e.g., 10 for EPA MCL)
        geocoded_only: Only return records with coordinates
        api_key: Your Muriel API key
        base_url: Override base API URL
        era: "recent" (default: the window states currently publish) or "all"
             (include the historical archive)
        cursor: ``next_cursor`` from the previous page, to continue from it
        added_since: Only results the state first published on or after this
             day ("YYYY-MM-DD" or a date), by ``date_added``
        added_until: Only results first published on or before this day

    Returns:
        A Page (a list) of nitrate test records; ``.has_more`` and ``.next()`` for more

    Example:
        >>> # Get nitrate above EPA MCL (10 mg/L)
        >>> records = get_nitrate(min_concentration=10, api_key='YOUR_API_KEY')
    """
    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    with MurielClient(**client_kwargs) as client:
        params: Dict[str, Any] = {}
        if detections_only:
            params["detections_only"] = True
        if min_concentration is not None:
            params["min_concentration"] = min_concentration
        if geocoded_only:
            params["geocoded_only"] = True

        if era:
            params["era"] = era
        add_added_params(params, added_since, added_until)
        return fetch_page(client, "/api/v1/records/nitrate", params, check_limit(limit), cursor)


@pageable
def get_dbps(
    limit: Optional[int] = MAX_RECORDS,
    detections_only: bool = False,
    min_concentration: Optional[float] = None,
    result_analyte_name: Optional[str] = None,
    geocoded_only: bool = False,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    era: Optional[str] = None,
    cursor: Optional[str] = None,
    added_since: Any = None,
    added_until: Any = None,
) -> Page:
    """
    Get disinfection by-products (DBPs) test results globally.

    Args:
        limit: Records to return, up to 10,000 (the default). One call is one
                request and 1 credit, whatever the limit.
        detections_only: Only return detected results (value > 0)
        min_concentration: Minimum concentration
        result_analyte_name: Filter by specific DBP (e.g., 'TTHM', 'HAA5')
        geocoded_only: Only return records with coordinates
        api_key: Your Muriel API key
        base_url: Override base API URL
        era: "recent" (default: the window states currently publish) or "all"
             (include the historical archive)
        cursor: ``next_cursor`` from the previous page, to continue from it
        added_since: Only results the state first published on or after this
             day ("YYYY-MM-DD" or a date), by ``date_added``
        added_until: Only results first published on or before this day

    Returns:
        A Page (a list) of DBP test records; ``.has_more`` and ``.next()`` for more

    Example:
        >>> # Get all DBP tests
        >>> records = get_dbps(limit=200, api_key='YOUR_API_KEY')

        >>> # Get only TTHM tests
        >>> tthm = get_dbps(result_analyte_name='TTHM', api_key='YOUR_API_KEY')
    """
    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    with MurielClient(**client_kwargs) as client:
        params: Dict[str, Any] = {}
        if detections_only:
            params["detections_only"] = True
        if min_concentration is not None:
            params["min_concentration"] = min_concentration
        if result_analyte_name:
            params["result_analyte_name"] = result_analyte_name
        if geocoded_only:
            params["geocoded_only"] = True

        if era:
            params["era"] = era
        add_added_params(params, added_since, added_until)
        return fetch_page(client, "/api/v1/records/dbps", params, check_limit(limit), cursor)


@pageable
def get_arsenic(
    limit: Optional[int] = MAX_RECORDS,
    detections_only: bool = False,
    min_concentration: Optional[float] = None,
    geocoded_only: bool = False,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    era: Optional[str] = None,
    cursor: Optional[str] = None,
    added_since: Any = None,
    added_until: Any = None,
) -> Page:
    """
    Get arsenic test results globally.

    Args:
        limit: Records to return, up to 10,000 (the default). One call is one
                request and 1 credit, whatever the limit.
        detections_only: Only return detected results (value > 0)
        min_concentration: Minimum concentration (e.g., 0.010 for EPA MCL)
        geocoded_only: Only return records with coordinates
        api_key: Your Muriel API key
        base_url: Override base API URL
        era: "recent" (default: the window states currently publish) or "all"
             (include the historical archive)
        cursor: ``next_cursor`` from the previous page, to continue from it
        added_since: Only results the state first published on or after this
             day ("YYYY-MM-DD" or a date), by ``date_added``
        added_until: Only results first published on or before this day

    Returns:
        A Page (a list) of arsenic test records; ``.has_more`` and ``.next()`` for more

    Example:
        >>> # Get arsenic above EPA MCL (10 ppb = 0.010 mg/L)
        >>> records = get_arsenic(min_concentration=0.010, api_key='YOUR_API_KEY')
    """
    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    with MurielClient(**client_kwargs) as client:
        params: Dict[str, Any] = {}
        if detections_only:
            params["detections_only"] = True
        if min_concentration is not None:
            params["min_concentration"] = min_concentration
        if geocoded_only:
            params["geocoded_only"] = True

        if era:
            params["era"] = era
        add_added_params(params, added_since, added_until)
        return fetch_page(client, "/api/v1/records/arsenic", params, check_limit(limit), cursor)


@pageable
def get_manganese(
    limit: Optional[int] = MAX_RECORDS,
    detections_only: bool = False,
    min_concentration: Optional[float] = None,
    geocoded_only: bool = False,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    era: Optional[str] = None,
    cursor: Optional[str] = None,
    added_since: Any = None,
    added_until: Any = None,
) -> Page:
    """
    Get manganese test results globally.

    Args:
        limit: Records to return, up to 10,000 (the default). One call is one
                request and 1 credit, whatever the limit.
        detections_only: Only return detected results (value > 0)
        min_concentration: Minimum concentration (e.g., 0.05 for EPA secondary MCL)
        geocoded_only: Only return records with coordinates
        api_key: Your Muriel API key
        base_url: Override base API URL
        era: "recent" (default: the window states currently publish) or "all"
             (include the historical archive)
        cursor: ``next_cursor`` from the previous page, to continue from it
        added_since: Only results the state first published on or after this
             day ("YYYY-MM-DD" or a date), by ``date_added``
        added_until: Only results first published on or before this day

    Returns:
        A Page (a list) of manganese test records; ``.has_more`` and ``.next()`` for more

    Example:
        >>> # Get manganese above EPA secondary MCL (0.05 mg/L)
        >>> records = get_manganese(min_concentration=0.05, api_key='YOUR_API_KEY')
    """
    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    with MurielClient(**client_kwargs) as client:
        params: Dict[str, Any] = {}
        if detections_only:
            params["detections_only"] = True
        if min_concentration is not None:
            params["min_concentration"] = min_concentration
        if geocoded_only:
            params["geocoded_only"] = True

        if era:
            params["era"] = era
        add_added_params(params, added_since, added_until)
        return fetch_page(client, "/api/v1/records/manganese", params, check_limit(limit), cursor)


@pageable
def get_vocs(
    limit: Optional[int] = MAX_RECORDS,
    detections_only: bool = False,
    min_concentration: Optional[float] = None,
    result_analyte_name: Optional[str] = None,
    geocoded_only: bool = False,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    era: Optional[str] = None,
    cursor: Optional[str] = None,
    added_since: Any = None,
    added_until: Any = None,
) -> Page:
    """
    Get volatile organic compounds (VOCs) test results globally.

    Args:
        limit: Records to return, up to 10,000 (the default). One call is one
                request and 1 credit, whatever the limit.
        detections_only: Only return detected results (value > 0)
        min_concentration: Minimum concentration
        result_analyte_name: Filter by specific VOC (e.g., 'BENZENE', 'TOLUENE')
        geocoded_only: Only return records with coordinates
        api_key: Your Muriel API key
        base_url: Override base API URL
        era: "recent" (default: the window states currently publish) or "all"
             (include the historical archive)
        cursor: ``next_cursor`` from the previous page, to continue from it
        added_since: Only results the state first published on or after this
             day ("YYYY-MM-DD" or a date), by ``date_added``
        added_until: Only results first published on or before this day

    Returns:
        A Page (a list) of VOC test records; ``.has_more`` and ``.next()`` for more

    Example:
        >>> # Get all VOC tests
        >>> records = get_vocs(limit=200, api_key='YOUR_API_KEY')

        >>> # Get only benzene tests
        >>> benzene = get_vocs(result_analyte_name='BENZENE', api_key='YOUR_API_KEY')
    """
    client_kwargs = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    with MurielClient(**client_kwargs) as client:
        params: Dict[str, Any] = {}
        if detections_only:
            params["detections_only"] = True
        if min_concentration is not None:
            params["min_concentration"] = min_concentration
        if result_analyte_name:
            params["result_analyte_name"] = result_analyte_name
        if geocoded_only:
            params["geocoded_only"] = True

        if era:
            params["era"] = era
        add_added_params(params, added_since, added_until)
        return fetch_page(client, "/api/v1/records/vocs", params, check_limit(limit), cursor)
