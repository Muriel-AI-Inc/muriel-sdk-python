"""The traditional functions: the request each one sends, and its errors.

No network: requests.Session.request is replaced with a stub that records the
call and returns a canned response.

    python -m pytest tests/test_traditional.py
    python tests/test_traditional.py          # without pytest
"""
import os

import requests

import muriel
from muriel import (MurielCreditsError, MurielServerError, MurielValidationError,
                    SystemsClient, get_lead, get_results)

KEY = "muriel_live_" + "t" * 32
SENT = []


class _Resp:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = {"records": []} if body is None else body
        self.content = b"x"
        self.headers = {}

    def json(self):
        return self._body

    def raise_for_status(self):
        raise requests.HTTPError(str(self.status_code))


NEXT = {"resp": _Resp()}


def _request(self, method, url, params=None, json=None, timeout=None, **kw):
    SENT.append({"method": method, "url": url, "params": dict(params or {}),
                 "key": self.headers.get("X-API-Key"),
                 "user_agent": self.headers.get("User-Agent")})
    return NEXT["resp"]


requests.Session.request = _request


def _last():
    return SENT[-1]


def test_system_results_go_to_the_system_route():
    NEXT["resp"] = _Resp(body={"records": [{"pwsid": "IL0316000", "era": "historical"}]})
    rows = get_results(pwsid="il0316000", analyte="Lead", limit=10, api_key=KEY)
    s = _last()
    assert s["url"].endswith("/api/v1/records/system/IL0316000")
    assert s["params"]["limit"] == 10 and "Lead" in s["params"].values()
    assert s["key"] == KEY and rows[0]["era"] == "historical"


def test_state_and_group_are_filtered_on_the_server():
    NEXT["resp"] = _Resp()
    get_results(state="il", analyte_group="pfas", api_key=KEY)
    s = _last()
    assert s["url"].endswith("/api/v1/records/state/IL")
    assert s["params"]["analyte_group"] == "pfas"


def test_address_sends_radius():
    get_results(address="233 S Wacker Dr, Chicago, IL", radius_miles=5, api_key=KEY)
    s = _last()
    assert s["url"].endswith("/api/v1/records/address")
    assert s["params"]["radius_miles"] == 5


def test_era_is_passed_and_checked():
    get_lead(limit=5, era="all", api_key=KEY)
    assert _last()["url"].endswith("/api/v1/records/lead") and _last()["params"]["era"] == "all"
    try:
        get_results(pwsid="IL0316000", era="old", api_key=KEY)
        raise AssertionError("expected MurielValidationError")
    except MurielValidationError:
        pass


def test_added_since_and_until_are_sent_as_dates():
    import datetime
    get_results(state="ga", added_since="2026-12-01", added_until=datetime.date(2026, 12, 10),
                api_key=KEY)
    p = _last()["params"]
    assert p["added_since"] == "2026-12-01" and p["added_until"] == "2026-12-10"
    get_results(pwsid="GA1230087", added_since=datetime.datetime(2026, 12, 3, 9, 30), api_key=KEY)
    assert _last()["params"]["added_since"] == "2026-12-03" and "added_until" not in _last()["params"]


def test_added_since_on_every_feed_and_kept_by_next():
    from muriel import (get_arsenic, get_coliform, get_dbps, get_manganese, get_nitrate,
                        get_pfas, get_vocs)
    for fn in (get_lead, get_pfas, get_coliform, get_nitrate, get_dbps, get_arsenic,
               get_manganese, get_vocs):
        fn(limit=5, added_since="2026-12-01", api_key=KEY)
        assert _last()["params"]["added_since"] == "2026-12-01", fn.__name__
    NEXT["resp"] = _Resp(body={"records": [{"pwsid": "GA1"}],
                               "pagination": {"has_more": True, "next_cursor": "abc"}})
    page = get_lead(limit=1, added_since="2026-12-01", api_key=KEY)
    NEXT["resp"] = _Resp()
    page.next()
    assert _last()["params"]["added_since"] == "2026-12-01" and _last()["params"]["cursor"] == "abc"


def test_a_bad_added_since_is_refused_locally():
    n = len(SENT)
    for bad in ("12/01/2026", "yesterday", "2026-13-01"):
        try:
            get_results(state="GA", added_since=bad, api_key=KEY)
            raise AssertionError("expected MurielValidationError for " + bad)
        except MurielValidationError:
            pass
    assert len(SENT) == n


def test_records_model_has_date_added():
    from muriel.models import WaterQualityRecord
    r = WaterQualityRecord(result_uuid="u", state="GA", pwsid="GA1", system_name="X",
                           date_added="2026-12-04", date_added_earliest=None,
                           date_added_latest=None)
    assert r.date_added == "2026-12-04" and r.date_added_earliest is None
    assert WaterQualityRecord(result_uuid="u", state="GA", pwsid="GA1",
                              system_name="X").date_added is None


def test_cas_number_is_refused_locally():
    n = len(SENT)
    try:
        get_results(pwsid="IL0316000", cas_number="7439-92-1", api_key=KEY)
        raise AssertionError("expected MurielValidationError")
    except MurielValidationError:
        assert len(SENT) == n            # nothing was sent


def test_out_of_credits_is_a_credits_error_with_the_server_message():
    NEXT["resp"] = _Resp(402, {"detail": "Out of credits. REST API data requests cost 1 "
                                         "credit each (up to 10,000 records)."})
    try:
        get_results(pwsid="IL0316000", api_key=KEY)
        raise AssertionError("expected MurielCreditsError")
    except MurielCreditsError as exc:
        msg = str(exc)
        assert exc.status_code == 402
        assert msg.startswith("Out of Muriel API credits") and "buy more credits" in msg
        assert "info@murielai.io" in msg and "nothing was charged" in msg
        assert "10,000 records" in exc.server_message
    finally:
        NEXT["resp"] = _Resp()


def test_not_held_is_a_server_error():
    NEXT["resp"] = _Resp(501, {"detail": "Violation records are not available yet."})
    try:
        muriel.get_violations(pwsid="IL0316000", api_key=KEY)
        raise AssertionError("expected MurielServerError")
    except MurielServerError as exc:
        assert exc.status_code == 501
    finally:
        NEXT["resp"] = _Resp()


def test_environment_supplies_key_and_base_url():
    old = {k: os.environ.get(k) for k in ("MURIEL_API_KEY", "MURIEL_BASE_URL")}
    os.environ["MURIEL_API_KEY"] = KEY
    os.environ["MURIEL_BASE_URL"] = "http://localhost:8000"
    try:
        NEXT["resp"] = _Resp(body={"systems": [], "records": []})
        SystemsClient().get_systems(state="DE")
        s = _last()
        assert s["key"] == KEY and s["url"].startswith("http://localhost:8000/api/v1/systems/")
        get_results(pwsid="DE0000001")
        assert _last()["url"].startswith("http://localhost:8000/")
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        NEXT["resp"] = _Resp()


def test_plain_http_is_refused_except_localhost():
    try:
        get_results(pwsid="IL0316000", api_key=KEY, base_url="http://api.murielai.io")
        raise AssertionError("expected MurielAPIError")
    except muriel.MurielAPIError as exc:
        assert "https" in str(exc)
    get_results(pwsid="IL0316000", api_key=KEY, base_url="http://127.0.0.1:8080")
    assert _last()["url"].startswith("http://127.0.0.1:8080/")


def test_redirects_are_not_followed():
    r = _Resp(302)
    r.headers = {"Location": "https://elsewhere.example/steal"}
    NEXT["resp"] = r
    try:
        get_results(pwsid="IL0316000", api_key=KEY)
        raise AssertionError("expected MurielAPIError")
    except muriel.MurielAPIError as exc:
        assert exc.status_code == 302 and "not followed" in str(exc)
    finally:
        NEXT["resp"] = _Resp()


def test_redirects_are_disabled_on_the_request():
    seen = {}
    def spy(self, method, url, **kw):
        seen.update(kw)
        return _Resp()
    real = requests.Session.request
    requests.Session.request = spy
    try:
        get_results(pwsid="IL0316000", api_key=KEY)
    finally:
        requests.Session.request = real
    assert seen.get("allow_redirects") is False


def test_systems_limit_none_pages_through_the_whole_state():
    from muriel.endpoints import systems as sysmod
    calls = []
    total = 5

    def paging(self, method, url, params=None, json=None, timeout=None, **kw):
        p = dict(params or {})
        calls.append(p)
        lo, n = int(p["offset"]), int(p["limit"])
        recs = [{"pwsid": f"IL{i:07d}"} for i in range(lo, min(lo + n, total))]
        return _Resp(body={"state": "IL", "records": recs, "systems": [r["pwsid"] for r in recs],
                           "system_count": len(recs), "total_systems": total,
                           "has_more": lo + len(recs) < total})

    real, old_page = requests.Session.request, sysmod.MAX_PAGE
    requests.Session.request, sysmod.MAX_PAGE = paging, 2
    try:
        resp = muriel.get_systems(state="il", limit=None, api_key=KEY)
        one = muriel.get_systems(state="IL", limit=2, offset=2, api_key=KEY)
    finally:
        requests.Session.request, sysmod.MAX_PAGE = real, old_page
    assert [c["offset"] for c in calls[:3]] == [0, 2, 4] and len(calls) == 4
    assert resp["system_count"] == resp["total_systems"] == 5
    assert len(set(resp["systems"])) == 5 and resp["has_more"] is False and resp["limit"] is None
    assert calls[-1] == {"limit": 2, "offset": 2} and one["system_count"] == 2


# ---- one request per call, and looping with Page.next() / cursor= ----------

MAX = 10_000


def _paged(total, cap=None):
    """A fake offset-paged server (system, state, address routes): at most
    10,000 a request, `pagination` on each response, an optional offset cap."""
    def req(self, method, url, params=None, json=None, timeout=None, **kw):
        p = dict(params or {})
        SENT.append({"method": method, "url": url, "params": p, "key": self.headers.get("X-API-Key")})
        off, lim = int(p.get("offset", 0)), int(p["limit"])
        assert lim <= MAX, "the API rejects a limit over 10,000"
        n = max(0, min(lim, total - off))
        more = off + n < total
        capped = cap is not None and more and off + lim >= cap
        return _Resp(body={"records": [{"i": off + k} for k in range(n)], "total_records": total,
                           "pagination": {"offset": off, "has_more": more and not capped,
                                          "offset_limit_reached": capped,
                                          "max_offset": cap or 1_000_000}})
    return req


def _cursor_feed(total, fail_once_at=None):
    """A fake feed route paging with pagination.next_cursor (the position, as a
    string); optionally rate-limits one request once."""
    state = {"failed": False}

    def req(self, method, url, params=None, json=None, timeout=None, **kw):
        p = dict(params or {})
        SENT.append({"method": method, "url": url, "params": p, "key": self.headers.get("X-API-Key")})
        at, lim = int(p.get("cursor", 0)), int(p["limit"])
        assert lim <= MAX, "the API rejects a limit over 10,000"
        assert "offset" not in p, "a cursor route is never sent an offset"
        if fail_once_at is not None and at == fail_once_at and not state["failed"]:
            state["failed"] = True
            return _Resp(429, {"detail": "Rate limit: 60 requests a minute per key."})
        n = max(0, min(lim, total - at))
        more = at + n < total
        return _Resp(body={"records": [{"i": at + k} for k in range(n)],
                           "pagination": {"has_more": more,
                                          "next_cursor": str(at + n) if more else None}})
    return req


def _with(fake, fn):
    saved = requests.Session.request
    requests.Session.request = fake
    try:
        return fn()
    finally:
        requests.Session.request = saved


def test_a_feed_is_one_request_of_at_most_10000():
    SENT.clear()
    page = _with(_cursor_feed(25_000), lambda: get_lead(api_key=KEY))
    assert len(SENT) == 1 and SENT[0]["params"]["limit"] == MAX
    assert len(page) == MAX and isinstance(page, list)
    assert page.has_more and page.next_cursor == "10000"


def test_next_continues_with_the_same_filters_one_request_a_page():
    SENT.clear()

    def loop():
        page = get_lead(min_concentration=0.015, api_key=KEY)
        rows = list(page)
        while page.has_more:
            page = page.next()
            rows += page
        return rows, page
    rows, last = _with(_cursor_feed(25_000), loop)
    assert [r["i"] for r in rows] == list(range(25_000))
    assert [s["params"].get("cursor") for s in SENT] == [None, "10000", "20000"]
    assert all(s["params"]["min_concentration"] == 0.015 for s in SENT)
    assert not last.has_more and last.next_cursor is None and last.next() == []


def test_cursor_argument_does_what_next_does():
    SENT.clear()
    page = _with(_cursor_feed(25_000), lambda: get_lead(cursor="20000", api_key=KEY))
    assert SENT[0]["params"]["cursor"] == "20000" and len(page) == 5_000 and not page.has_more


def test_a_limit_over_10000_is_refused_and_says_how_to_loop():
    import pytest
    SENT.clear()
    with pytest.raises(MurielValidationError, match=r"page\.next\(\)"):
        get_lead(limit=50_000, api_key=KEY)
    with pytest.raises(MurielValidationError):
        get_results(pwsid="IL0316000", limit=10_001, api_key=KEY)
    with pytest.raises(MurielValidationError):
        muriel.get_latest(limit=20_000, api_key=KEY)
    assert SENT == []


def test_limit_none_is_one_full_page_with_a_warning():
    import pytest
    SENT.clear()
    with pytest.warns(UserWarning, match="no longer fetches every record"):
        page = _with(_cursor_feed(25_000), lambda: get_lead(limit=None, api_key=KEY))
    assert len(SENT) == 1 and len(page) == MAX and page.has_more


def test_limit_left_out_is_still_ten():
    SENT.clear()
    rows = _with(_paged(2_500), lambda: get_results(pwsid="IL0316000", api_key=KEY))
    assert len(rows) == 10 and len(SENT) == 1 and SENT[0]["params"]["limit"] == 10


def test_a_system_pages_by_offset_and_knows_its_total():
    SENT.clear()

    def two():
        page = get_results(pwsid="IL0316000", limit=MAX, api_key=KEY)
        return page, page.next()
    first, second = _with(_paged(15_000), two)
    assert [s["params"]["offset"] for s in SENT if "offset" in s["params"]] == [10_000]
    assert "offset" not in SENT[0]["params"]
    assert first.total == 15_000 and first.next_cursor == "offset:10000"
    assert len(second) == 5_000 and second[0]["i"] == 10_000 and not second.has_more


def test_paging_starts_from_the_offset_given():
    SENT.clear()

    def run():
        page = get_results(pwsid="IL0316000", limit=1_000, offset=1_500, api_key=KEY)
        return page, page.next()
    first, second = _with(_paged(5_000), run)
    assert first[0]["i"] == 1_500 and second[0]["i"] == 2_500


def test_a_state_query_stops_at_the_offset_cap_and_says_so():
    import pytest
    SENT.clear()
    with pytest.warns(UserWarning, match="paging limit"):
        page = _with(_paged(500_000, cap=100_000),
                     lambda: get_results(state="IL", analyte="Lead", limit=MAX,
                                         cursor="offset:90000", api_key=KEY))
    assert len(page) == MAX and not page.has_more


def test_limit_zero_is_refused():
    import pytest
    with pytest.raises(MurielValidationError):
        get_results(pwsid="IL0316000", limit=0, api_key=KEY)


def test_a_rate_limited_request_is_retried_not_lost():
    from muriel import paging
    saved, paging.RATE_LIMIT_WAIT = paging.RATE_LIMIT_WAIT, 0
    try:
        SENT.clear()
        page = _with(_cursor_feed(2_500, fail_once_at=0), lambda: muriel.get_pfas(api_key=KEY))
    finally:
        paging.RATE_LIMIT_WAIT = saved
    assert len(page) == 2_500 and len(SENT) == 2


def test_an_older_server_without_a_cursor_gives_one_page():
    SENT.clear()
    old = lambda self, method, url, params=None, **kw: (
        SENT.append({"params": dict(params or {})}) or
        _Resp(body={"records": [{"i": k} for k in range(1000)], "pagination": None}))
    page = _with(old, lambda: get_lead(api_key=KEY))
    assert len(page) == 1000 and len(SENT) == 1 and not page.has_more


def test_an_analyte_group_query_follows_the_cursor():
    SENT.clear()

    def run():
        page = get_results(analyte_group="pfas", limit=MAX, api_key=KEY)
        return page, page.next()
    first, second = _with(_cursor_feed(12_100), run)
    assert len(first) == MAX and len(second) == 2_100
    assert SENT[-1]["url"].endswith("/api/v1/records/group/pfas")
    assert SENT[-1]["params"]["cursor"] == "10000"


def test_a_feed_limit_of_zero_is_refused():
    import pytest
    with pytest.raises(MurielValidationError):
        get_lead(limit=0, api_key=KEY)


def test_a_rate_limit_error_says_how_long_to_wait():
    import pytest
    from muriel import MurielRateLimitError, paging
    # Retries off for this one: it is about the error the last try raises.
    saved, paging.RATE_LIMIT_TRIES = paging.RATE_LIMIT_TRIES, 1
    r = _Resp(429, {"detail": "Rate limit: 60 requests a minute per key. Wait and retry."})
    r.headers = {"Retry-After": "20"}
    NEXT["resp"] = r
    with pytest.raises(MurielRateLimitError) as info:
        get_results(pwsid="IL0316000", api_key=KEY)
    assert info.value.retry_after == 20 and info.value.status_code == 429
    NEXT["resp"] = _Resp()
    paging.RATE_LIMIT_TRIES = saved


def test_requests_say_they_come_from_this_package():
    SystemsClient(api_key=KEY).get_systems(state="DE")
    ua = _last()["user_agent"]
    assert ua.startswith(f"muriel-python/{muriel.__version__} python/"), ua



def test_exceedances_go_to_their_route_with_their_filters():
    import datetime
    from muriel import get_exceedances
    hit = {"pwsid": "TX1010013", "result_analyte_name": "E. COLI",
           "exceedance": {"type": "e_coli_positive", "standard": "Escherichia coli (E. coli)"}}
    NEXT["resp"] = _Resp(body={"records": [hit], "pagination": {"has_more": True,
                                                                "next_cursor": "c1"}})
    page = get_exceedances(state="tx", type=["e_coli", "MCL"], contaminant="E. coli",
                           start_date=datetime.date(2026, 1, 1), added_since="2026-12-01",
                           era="all", limit=50, api_key=KEY)
    s = _last()
    assert s["url"].endswith("/api/v1/records/exceedances")
    p = s["params"]
    assert p["state"] == "TX" and p["type"] == "e_coli,mcl" and p["contaminant"] == "E. coli"
    assert p["start_date"] == "2026-01-01" and p["added_since"] == "2026-12-01"
    assert p["era"] == "all" and p["limit"] == 50 and p["sort"] == "recent"
    assert page[0]["exceedance"]["type"] == "e_coli_positive" and page.has_more
    page.next()
    assert _last()["params"]["cursor"] == "c1" and _last()["params"]["type"] == "e_coli,mcl"


def test_exceedances_refuse_a_bad_type_state_or_era_locally():
    from muriel import get_exceedances
    for kw in ({"type": "smcl"}, {"state": "Texas"}, {"era": "old"}, {"start_date": "12/01/2026"},
               {"sort": "none"}):
        n = len(SENT)
        try:
            get_exceedances(api_key=KEY, **kw)
        except MurielValidationError:
            assert len(SENT) == n, kw   # nothing was sent
        else:
            raise AssertionError(f"accepted {kw}")


def test_exceedances_are_newest_first_unless_asked():
    from muriel import get_exceedances
    get_exceedances(api_key=KEY)
    assert _last()["params"]["sort"] == "recent"
    get_exceedances(sort="oldest", api_key=KEY)
    assert _last()["params"]["sort"] == "oldest"


def test_records_model_has_exceedance():
    from muriel.models import WaterQualityRecord
    r = WaterQualityRecord(result_uuid="u", state="GA", pwsid="GA1", system_name="X",
                           exceedance={"type": "mcl", "times_limit": 2.5})
    assert r.exceedance["times_limit"] == 2.5
    assert WaterQualityRecord(result_uuid="u", state="GA", pwsid="GA1",
                              system_name="X").exceedance is None

if __name__ == "__main__":
    import sys
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print("FAIL", name, repr(exc))
    print("\nALL TESTS PASS" if not failed else f"\n{failed} FAILED")
    sys.exit(1 if failed else 0)
