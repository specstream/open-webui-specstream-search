# Open WebUI web search with SpecStream: replace SearXNG, Google PSE or Tavily in two fields

Give every model in [Open WebUI](https://github.com/open-webui/open-webui) live web search and a page loader from [SpecStream](https://specstream.ai/web-search/open-webui?src=gh-openwebui), the live web data engine. First on WideSearch and 99 on SimpleQA Verified, at $1 per 1,000 fast searches with a 937 ms median over 6,548 live calls in the 7 days to December 1, 2026. Nothing to host: no SearXNG container and no engine scraping from your server.

Three ways in. Pick one, or use the first with the third.

| | What you set | Best for |
|---|---|---|
| 1. External search and loader | two URLs and your key in Admin settings | the web search toggle in every chat |
| 2. SearXNG query URL | one URL with your key in it | an install already set up for SearXNG |
| 3. The Tool in this repo | paste one file, key in Valves | models that call search, read pages and data lists on their own |

Get a key under Agents & API at [specstream.ai/workspace](https://specstream.ai/workspace). A new account gets $2 of credit with no card, which is 2,000 fast searches.

## 1. External web search and loader (no code)

Admin Panel, Settings, Web Search:

| Field | Value |
|---|---|
| Web Search Engine | `external` |
| External Web Search URL | `https://api.specstream.ai/openwebui/search` |
| External Web Search API Key | your SpecStream key |
| Web Loader Engine | `external` |
| External Web Loader URL | `https://api.specstream.ai/openwebui/loader` |
| External Web Loader API Key | your SpecStream key |

Open WebUI posts `{query, count}` to the search URL and gets back `link`, `title` and `snippet` for each result. It posts the result URLs to the loader in batches of 20 and gets back each page's main text as Markdown, PDFs and Office files included, through the Extract API at $0.80 per 1,000 pages.

The same on a new install, from `docker-compose.yml` in this repo:

```bash
cp .env.example .env            # put your key in .env
docker compose up -d            # http://localhost:3000
```

The environment seeds Open WebUI's settings on its first start; after that the Admin Panel holds them. Field and variable names were read from Open WebUI v0.13.5's `config.py` and `routers/retrieval.py`.

## 2. SearXNG query URL

Keep Web Search Engine on `searxng` and set:

```
SearXNG Query URL    https://api.specstream.ai/searxng/YOUR_SPECSTREAM_KEY/search
```

Open WebUI adds `q` and `format=json` itself and reads SearXNG's JSON shape back. Older installs with `?q=<query>` in the URL work too. More: [hosted SearXNG API](https://specstream.ai/searxng-hosted-api) and [moving from SearXNG](https://specstream.ai/migrate/searxng).

## 3. The Tool

Workspace, Tools, plus, then paste [`specstream_search_tool.py`](specstream_search_tool.py) and save. Open the gear (Valves) and paste your key; each user can set their own key in User Valves instead. Turn the tool on for a chat or a model.

| Method | What the model gets | Key |
|---|---|---|
| `search_web` | a direct answer when the pages give one, then ranked results with URL, title, date and snippet, each shown as a source under the reply | yes |
| `read_pages` | up to 20 pages, PDFs or Office files as Markdown | yes |
| `find_data_lists` | ready public data lists by words, with rows and price | no |
| `read_data_list_sample` | the 10 newest rows of a list, each with its source URL | no |

Valves: `results` per search (default 8), `fast` (on: $1 per 1,000; off: the default tier at $5 per 1,000) and `page_chars` kept per page.

## Tested

`python -m unittest discover tests` (needs `pydantic`) runs the Tool as Open WebUI calls it, in a clean Python 3.12 container: against a local stub of the API's reply shapes with a null answer, null titles and dates, a duplicate URL and a page the site refused, then live on the no key routes (`find_data_lists` and `read_data_list_sample` on Texas bank failures, 911 rows on Dec 2, 2026). Without a key, `/openwebui/search` and `/openwebui/loader` answer 401 with a `detail` message, which Open WebUI logs.

## Prices

| | Price |
|---|---|
| Free credit on sign-up | $2, which is 2,000 fast searches, no card |
| Fast search, every Open WebUI route | $1 per 1,000 |
| Default search tier | $5 per 1,000 |
| Page loader and `read_pages` | $0.80 per 1,000 pages |
| [Monthly Pro Pass](https://specstream.ai/v1/billing/credit-plans/checkout?plan=starter) | $49 a month: 5,000 ready list rows a month and $49 of API credit |

The same key answers 70 drop-in APIs on 78 routes, so code built for Google Custom Search, Bing, Tavily, Exa or Firecrawl changes only its base address.

* SpecStream for Open WebUI: [specstream.ai/integrations/open-webui](https://specstream.ai/integrations/open-webui)
* Moving from Open WebUI's other engines: [specstream.ai/migrate/openwebui](https://specstream.ai/migrate/openwebui)
* Search API: [specstream.ai/search-api](https://specstream.ai/search-api)
* Benchmarks: [specstream.ai/benchmarks](https://specstream.ai/benchmarks)
* Prices: [specstream.ai/pricing](https://specstream.ai/pricing)

## Related data and plans

* Side by side: [SerpApi alternative](https://specstream.ai/alternatives/serpapi), [Exa alternative](https://specstream.ai/alternatives/exa), [Tavily alternative](https://specstream.ai/alternatives/tavily), [Firecrawl alternative](https://specstream.ai/alternatives/firecrawl)
* Open samples with DOIs: [SpecStream tools](https://zenodo.org/records/23904369) and [Open Web Authority 100K](https://zenodo.org/records/24798026)
* API reference, quickstarts and the MCP server: [specstream.ai/docs](https://specstream.ai/docs)
* Every request ready to run in Postman: [SpecStream API collection](https://www.postman.com/specstream-9463290/specstream/collection/b1o0cmn/specstream-api)
* Ready datasets searched in plain words: [dataset finder](https://specstream.ai/tools/dataset-finder)
* Current offers: [specstream.ai/deals](https://specstream.ai/deals)
* Monthly plans: Starter $49, Growth $199 and Scale $499, each fee paid back as API credit; Enterprise from $2,500 a month. Every new account starts with $2 of credit, no card: [specstream.ai/pricing](https://specstream.ai/pricing)

## License

MIT
