# Muriel Python SDK

[Muriel](https://murielai.io) is the AI agent for U.S. drinking water data. It
answers plain-English questions about any public water system from the
monitoring results states publish, checks them against federal limits, and
shows the records behind every answer.

There are three ways to use it, and this README covers them in the order most
people need them:

1. **[In your AI assistant](#1-use-muriel-in-your-ai-assistant-mcp-connector)**:
   add the Muriel connector to Claude, ChatGPT, Cursor, VS Code or any MCP
   client and ask in the chat you already use. No code, no key.
2. **[The agent, from code](#2-ask-the-agent-from-code)**: `muriel.query("...")`
   sends a question to the same agent and returns the answer, the records it
   used, and any CSV it produced, shaped the way your program needs.
3. **[The REST API](#3-query-the-rest-api-directly)**: exact, parameter-driven
   queries for one system's history, one contaminant nationwide, every system
   in a state, or the system serving an address. Use this package's functions or
   call it over HTTP from any language.

All three draw on the same data and the same Muriel account and credits.

## What Muriel covers

- **92 million+ results** from **33 states** and **63,000+ water systems**
- **Current:** many states update daily, often within days of sampling
- **Deep:** some states go back to the 1970s
- **Every contaminant states test for:** lead and copper, PFAS, nitrate,
  disinfection byproducts, arsenic, coliform, VOCs and more

Every answer is built from the sample results themselves, not from summaries or
annual reports, and says how current each state's data is. A gap is never
passed off as a clean record. See exactly which states, contaminants and years
are covered, live, at [murielai.io/overview](https://murielai.io/overview).

Muriel is built for people who work with drinking water: utilities and the
regulators who oversee them, and the labs, engineering firms and vendors who
serve them.

---

## 1. Use Muriel in your AI assistant (MCP connector)

The quickest way to put Muriel to work. Add one URL to your assistant, sign in
to your Muriel account and click **Allow**. There is no API key to copy and
nothing to install.

**Connector URL:** `https://mcp.murielai.io/mcp`

| Assistant | How to add it |
|---|---|
| **Claude** (claude.ai and desktop) | Settings → Connectors → *Add custom connector* → name it Muriel, paste the URL → *Connect* |
| **Claude Code** | `claude mcp add --transport http --scope user muriel https://mcp.murielai.io/mcp`, then `/mcp` → muriel → *Authenticate* |
| **Cursor** | In `~/.cursor/mcp.json`: `{"mcpServers": {"muriel": {"url": "https://mcp.murielai.io/mcp"}}}` |
| **VS Code** (Copilot agent mode) | In `.vscode/mcp.json`: `{"servers": {"muriel": {"type": "http", "url": "https://mcp.murielai.io/mcp"}}}` |
| **ChatGPT** | Where custom connectors are enabled: Settings → Connectors → create one with the URL and OAuth |
| **Anything else** | Any client that supports remote MCP servers with OAuth takes the URL. For local-only (stdio) clients: `npx -y mcp-remote https://mcp.murielai.io/mcp` |

The first time your assistant uses Muriel it opens a Muriel page: sign in if
you need to, see what it is asking for, and click **Allow**. To disconnect,
use *Connected apps* on your [account page](https://murielai.io/account).

Then just ask, in the chat you already use:

> Anything new with Chicago's water this week?
>
> Which systems in Georgia had a nitrate result above the MCL in the last year?
>
> Where has PFOA or PFOS been detected above 4 ppt in Pennsylvania?

Your assistant calls Muriel whenever a question needs drinking water data and
answers from what Muriel returns. The connector gives it 16 read-only tools,
the same ones Muriel's own agent uses:

| Tools | What they answer |
|---|---|
| `find_water_system` | A utility or town name → its water system ID (PWSID) |
| `get_sample_results`, `summarize_sample_results`, `deep_history_search` | Individual results and summaries, current and archived |
| `get_notable_events`, `get_record_changes` | What changed in the latest updates |
| `analyte_trend` | Whether a contaminant is going up or down |
| `check_compliance_from_data`, `check_monitoring_gaps` | Running annual averages, 90th percentiles and missing samples |
| `rank_systems_by_size` | State-wide questions with no system named |
| `data_coverage`, `historical_depth` | What data exists for a state or system, and how far back |
| `lookup_standard`, `evaluate_result`, `resolve_analyte`, `search_regulations` | The federal standards and rules |

The connector can't see your Muriel conversations or documents, change your
account or buy anything. Full reference:
[murielai.io/developers](https://murielai.io/developers#connector).

---

## 2. Ask the agent from code

Install the package and set your key. Create a key on your
[account page](https://murielai.io/account).

```bash
pip install muriel
export MURIEL_API_KEY="muriel_live_..."
```

Every function reads `MURIEL_API_KEY`; you can also pass `api_key=` directly.

```python
import muriel

answer = muriel.query("Is Chicago's water meeting federal limits for lead and copper?")

print(answer.summary)                 # the answer, in plain English
for r in answer.results[:5]:          # the records it rests on
    print(r.get("sample_collection_date"), r.get("system_name"),
          r.get("result_analyte_name"), r.get("result_value"), r.get("result_unit"))
```

`muriel.query()` asks the same agent that answers at
[murielai.io](https://murielai.io). It works out which systems, contaminants and
dates the question is about, pulls the results, compares them with MCLs, action
levels and treatment rules, and tells you when a state's data is out of date.
Each answer carries:

| Field | What it holds |
|---|---|
| `summary` | The answer in plain English, as plain text |
| `summary_markdown` | The same answer with its Markdown formatting, as the web app shows it |
| `results`, `count` | The records the answer rests on. Sample results use the same fields as the REST API's records; other rows, such as events or rankings, have their own, so read them with `.get()` |
| `documents` | Any CSV or PDF the agent produced, with a download URL |
| `warning` | A caveat, when the data needs one |
| `execution_log` | The steps the agent took |
| `credits` | What the question used, and your balance after it |

### What you can ask

| | |
|---|---|
| **Compliance** | Which systems in Georgia had a nitrate result above the MCL in the last year? |
| **Trends** | Which systems are within 20% of an MCL and trending up? |
| **PFAS** | Where has PFOA or PFOS been detected above 4 ppt in Pennsylvania? |
| **What changed** | What new results were published in California this week? |
| **Market research** | Which Illinois systems serving over 50,000 people have detected PFAS? |

### Scope it

```python
answer = muriel.query("Any new detections?", pwsid="IL0316000", since="2026-01-01")
```

### Get exactly the fields you need

Pass a list of field names, a JSON schema, a Pydantic model or a list of them
(`List[Model]`), and the answer comes back in that shape, ready for a database,
a dashboard or another program:

```python
latest = muriel.query(
    "What was the most recent lead result for Chicago?",
    pwsid="IL0316000",
    schema=["sample_date", "result", "units", "above_action_level"],
)
```

```python
from typing import List
from pydantic import BaseModel
from muriel import Agent

class SystemSummary(BaseModel):
    pwsid: str
    system_name: str
    total_samples: int
    contaminants_found: List[str]

summary = Agent().query("Summarize water quality for IL0316000.", schema=SystemSummary)
print(summary.system_name, summary.total_samples)
```

```python
from typing import List, Optional

class Exceedance(BaseModel):
    pwsid: str
    system_name: str
    analyte: str
    concentration: float
    units: str
    mcl: Optional[float] = None
    sample_date: str

hits = Agent().query("Nitrate results above the MCL in Iowa this year.", schema=List[Exceedance])
for h in hits:
    print(h.system_name, h.concentration, h.units)
```

### From question to CSV

Ask for an export and the file comes back with the answer:

```python
answer = muriel.query("Which systems in Oregon have a lead 90th percentile above 10 ppb? "
                      "Export it to a CSV, largest systems first.")
for doc in answer.documents:
    print(doc["filename"], doc["url"])
```

---

## 3. Query the REST API directly

When you know exactly what you want, such as one system's full history or one
contaminant across the country, query the data directly. Same key as above.

```python
from muriel import get_results, get_lead, get_systems

# One water system, history included
rows = get_results(pwsid="IL0316000", analyte="Lead", limit=100)

# A whole state, or one group of contaminants
rows = get_results(state="IL", analyte_group="pfas", limit=500)

# The water system that serves an address, then systems nearby
rows = get_results(address="121 N LaSalle St, Chicago, IL", radius_miles=10)

# The latest lead results nationwide
rows = get_lead(limit=50, detections_only=True)

# Every water system in a state, with size and latest sample
# (limit=None pages through them all; resp["total_systems"] is the state's count)
resp = get_systems(state="IL", limit=None)
```

The same calls work from any language over HTTP:

```bash
curl "https://api.murielai.io/api/v1/records/system/IL0316000?result_analyte_name=Lead&limit=12" \
  -H "X-API-Key: $MURIEL_API_KEY"
```

Every record has the same fields whichever state it came from: the system, the
contaminant, the value as published and converted to mg/L, the sample date, the
place where known, and `era`: `"recent"` for the window states currently
publish, `"historical"` for the archive. Pass `era="all"` to include history in
the national feeds, or `era="recent"` to limit a system or state query to
current results.

### What's new since you last looked: `date_added`

Every record also carries `date_added`: the day the state first published the
result. A sample collected on 3 November can appear on the state's site weeks
later, so the collection date can't tell you what's new. `date_added` can.
Filter on it with `added_since` and `added_until` (`"YYYY-MM-DD"` or a `date`),
on `get_results()` and every contaminant feed:

```python
from datetime import date, timedelta
from muriel import get_results, get_lead

# Everything Georgia published in the last week
week = get_results(state="GA", added_since=date.today() - timedelta(days=7), limit=10_000)

# New lead results nationwide since 1 December, one page at a time
page = get_lead(added_since="2026-12-01")
while page.has_more:
    page = page.next()            # keeps added_since
```

When Muriel's checks of a state were more than a day apart, `date_added` is the
middle of that gap, and `date_added_earliest` and `date_added_latest` bound it;
otherwise those two are `None`. Results a state had already published before
Muriel began watching it have `date_added = None`, and the `added_since` and
`added_until` filters leave them out.

### Only what matters: `get_exceedances`

`get_exceedances()` returns only the results that cross a line: a result above
its federal MCL, a lead or copper tap above the action level, or a total
coliform or E. coli positive. Each record carries an `exceedance` dict with the
standard, its limit and how far over it the result is:

```python
from muriel import get_exceedances

# New E. coli positives in Texas since 1 December
for r in get_exceedances(state="TX", type="e_coli", added_since="2026-12-01"):
    print(r["system_name"], r["sample_collection_date"], r["result_sample_point"])

# Every MCL exceedance on record for one system, worst first
hits = get_exceedances(pwsid="IL0316000", type="mcl", era="all")
hits.sort(key=lambda r: r["exceedance"]["times_limit"] or 0, reverse=True)
```

`type` is `"mcl"`, `"action_level"`, `"bacteria"` (coliform and E. coli) or
`"e_coli"`, or a list of them; leave it out for all. `contaminant` narrows to
one ("Lead", "NITRATE"). It takes the same `state`, `pwsid`, dates,
`added_since`/`added_until`, `era` and paging as the other functions.

| `exceedance` field | Meaning |
|---|---|
| `type` | `mcl`, `action_level`, `coliform_positive` or `e_coli_positive` |
| `standard`, `basis` | The federal standard and its kind (MCL, action level, treatment technique) |
| `limit`, `limit_unit` | The limit as the standard states it |
| `limit_mgl` | The limit in mg/L, for mass concentrations |
| `times_limit` | The result divided by the limit; `None` for positives |
| `acute` | Whether the standard is acute (nitrate, E. coli) |

A single result above a limit is a screening signal, not a violation. Most MCLs
are judged on a running annual average, lead and copper on the 90th percentile
of a round of tap samples, and a coliform positive triggers repeat sampling.
The state primacy agency decides violations, and state limits can be stricter.
Secondary standards, and names the crosswalk cannot match to a federal standard
with confidence, are left out.

| Function | What it returns |
|---|---|
| `get_results()` | Results by system, state, analyte group or address, with filters for dates, detections, concentration and analyte |
| `get_latest()`, `get_lead()`, `get_pfas()`, `get_coliform()`, `get_nitrate()`, `get_dbps()`, `get_arsenic()`, `get_manganese()`, `get_vocs()` | The latest results for one contaminant, nationwide |
| `get_exceedances()` | Only results above a federal MCL or action level, and coliform or E. coli positives |
| `get_systems()` | Water systems in a state; `limit=None` for all of them, or page with `offset` |
| `get_state_sampling_points()`, `get_sampling_point_geocoding()` | Sampling points with a location |
| `get_state_facilities()`, `get_facility_geocoding()` | Facilities with a location, where states publish them |
| `SamplesClient`, `SystemsClient` | The same calls as objects |

### One request per call, and how to get more

Every data function makes **one request: up to 10,000 records for 1 credit**,
whatever the limit. Feeds such as `get_lead()` return up to 10,000 by default;
`get_results()` returns 10 unless you ask for more. What comes back is a
`Page`, a list of records with `has_more` and `next_cursor` attached, so a
bigger pull is a loop you can see, one credit a page:

```python
from muriel import get_lead

page = get_lead(detections_only=True)      # up to 10,000 records, 1 credit
rows = list(page)
while page.has_more:
    page = page.next()                     # the next 10,000, 1 credit
    rows += page
```

`page.next()` repeats the call with the same arguments from where the last page
ended; passing `cursor=page.next_cursor` to the same function does the same
thing. A limit over 10,000 is refused with that loop in the error. Narrow a
query (`detections_only`, `min_concentration`, `start_date`, an analyte) to get
what you need in fewer pages. A state query pages up to 100,000 records deep;
one system (`pwsid=`) pages through its whole record.

Monitoring requirements and
violation records (`get_requirements`, `get_violations`) are not available yet;
ask the agent about monitoring gaps and exceedances instead.

Interactive reference for every route and field:
[api.murielai.io/docs](https://api.murielai.io/docs).

---

## Pricing

One balance of credits on your Muriel account covers all three:

- **An agent question**, in the app or from code, is metered on the work it
  takes: typically 1–3 credits, never more than 8.
- **REST API data requests** (every function in section 3) cost 1 credit each,
  up to 10,000 records. A request that returns nothing is free.
- **The connector's tool calls** cost 1 credit per 1,000 records returned,
  added up across calls.

Every account gets 8 free credits a month, usable on any of them. For more,
email [info@murielai.io](mailto:info@murielai.io).

## Errors

```python
from muriel import MurielAPIError, MurielCreditsError, get_results

try:
    rows = get_results(pwsid="IL0316000")
except MurielCreditsError as e:
    print(e)   # "Out of Muriel API credits ... To buy more credits, email info@murielai.io ..."
except MurielAPIError as e:
    print(e.status_code, e.message)
```

| Exception | When |
|---|---|
| `MurielAuthenticationError` | Missing or invalid API key (401) |
| `MurielValidationError` | A bad parameter (400) |
| `MurielCreditsError` | Out of API credits (402). The call was not run and nothing was charged; the message says how to buy more (email info@murielai.io). `e.balance` has the balance when known |
| `MurielNotFoundError` | Unknown system or resource (404) |
| `MurielRateLimitError` | Too many requests (429); wait and retry |
| `MurielServerError` | Not available (501), or a server error worth retrying (5xx) |

All of them inherit from `MurielAPIError`. Keys are only ever sent over HTTPS,
and never forwarded on a redirect.

## Good to know

Muriel is a research and analysis tool, not a compliance determination.
Results are as states published them; coverage varies by state, and the
absence of a result is never evidence of compliance. Only your state primacy
agency can say whether a system is in compliance.

## Documentation

- Guides and SDK reference: [docs.murielai.io](https://docs.murielai.io)
- MCP connector reference: [murielai.io/developers](https://murielai.io/developers#connector)
- REST API reference: [api.murielai.io/docs](https://api.murielai.io/docs)
- JavaScript and TypeScript: `npm install @muriel-ai/sdk` ([github.com/Muriel-AI-Inc/muriel-sdk-js](https://github.com/Muriel-AI-Inc/muriel-sdk-js))

## Support

- Email: [info@murielai.io](mailto:info@murielai.io)
- Issues: [github.com/Muriel-AI-Inc/muriel-sdk-python/issues](https://github.com/Muriel-AI-Inc/muriel-sdk-python/issues)

## License

MIT. Copyright (c) 2024-2026 Muriel AI, Inc. Use of Muriel is governed by the
terms at [murielai.io/terms](https://murielai.io/terms).
