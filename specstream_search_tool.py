"""
title: SpecStream Live Web Search
author: SpecStream
author_url: https://specstream.ai
git_url: https://github.com/specstream/open-webui-specstream-search
description: Live web search, any page as Markdown, and public data lists for your models, with each source shown under the answer. First on WideSearch and 99 on SimpleQA Verified; $1 per 1,000 fast searches.
required_open_webui_version: 0.6.31
version: 1.0.0
license: MIT
"""

import asyncio
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional

from pydantic import BaseModel, Field

API = os.environ.get("SPECSTREAM_API_BASE", "https://api.specstream.ai").rstrip("/")
GET_KEY = "Add your SpecStream API key in this tool's Valves. Create one under Agents & API at https://specstream.ai/workspace (a new account gets $2 of credit, no card)."


def _call(method: str, path: str, key: str = "", params: Optional[dict] = None, body: Optional[dict] = None) -> dict:
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    headers = {"User-Agent": "specstream-open-webui-search/1.0", "Accept": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=90) as answer:
            return json.loads(answer.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        text = error.read().decode("utf-8", "replace")
        if error.code in (401, 402) and not key:
            raise RuntimeError(GET_KEY) from None
        try:
            detail = json.loads(text)
            message = detail.get("error")
            message = (message or {}).get("message") if isinstance(message, dict) else message
            message = message or detail.get("detail") or text[:300]
        except ValueError:
            message = text[:300]
        raise RuntimeError(f"SpecStream answered HTTP {error.code}: {message}") from None
    except urllib.error.URLError as error:
        raise RuntimeError(f"Could not reach SpecStream: {error.reason}") from None


class Tools:
    class Valves(BaseModel):
        api_key: str = Field(default="", description="SpecStream API key, from Agents & API at specstream.ai/workspace")
        results: int = Field(default=8, ge=1, le=20, description="Results per search")
        fast: bool = Field(default=True, description="Fast tier: $1 per 1,000 searches, 937 ms median. Off: the default tier at $5 per 1,000")
        page_chars: int = Field(default=12000, ge=1000, le=100000, description="Most characters kept from each page read")

    class UserValves(BaseModel):
        api_key: str = Field(default="", description="Your own SpecStream API key; used instead of the admin's when set")

    def __init__(self):
        self.valves = self.Valves()
        self.citation = False  # the tool sends its own sources

    def _key(self, user: Optional[dict]) -> str:
        valves = (user or {}).get("valves")
        own = getattr(valves, "api_key", "") if valves is not None else ""
        return (own or self.valves.api_key or os.environ.get("SPECSTREAM_API_KEY", "")).strip()

    @staticmethod
    async def _status(emitter: Any, text: str, done: bool = False) -> None:
        if emitter:
            await emitter({"type": "status", "data": {"description": text, "done": done}})

    @staticmethod
    async def _source(emitter: Any, name: str, url: str, text: str) -> None:
        if emitter and url:
            await emitter({"type": "citation", "data": {"document": [text or name or url],
                                                        "metadata": [{"source": url, "name": name or url}],
                                                        "source": {"name": name or url, "url": url}}})

    async def search_web(self, query: str, __user__: Optional[dict] = None, __event_emitter__: Any = None) -> str:
        """
        Search the live web and return a direct answer when the pages give one, plus ranked results with URL, title, date and snippet.
        Use it for anything recent or anything you are not sure of.
        :param query: The question or keywords to search for.
        :return: JSON with answer and results.
        """
        key = self._key(__user__)
        if not key:
            return GET_KEY
        await self._status(__event_emitter__, f"Searching the live web for {query}")
        params = {"q": query, "num": self.valves.results}
        if self.valves.fast:
            params["speed"] = "fast"
        try:
            data = (await asyncio.to_thread(_call, "GET", "/v1/web-search", key, params)).get("data") or {}
        except RuntimeError as error:
            await self._status(__event_emitter__, "Search failed", True)
            return str(error)
        results = []
        for source in data.get("sources") or []:
            item = {k: source.get(k) for k in ("title", "url", "snippet", "published") if source.get(k)}
            results.append(item)
            await self._source(__event_emitter__, item.get("title", ""), item.get("url", ""), item.get("snippet", ""))
        answer = data.get("answer") or {}
        await self._status(__event_emitter__, f"{len(results)} results", True)
        return json.dumps({"answer": answer.get("value"), "answer_page": answer.get("page"), "results": results}, ensure_ascii=False)

    async def read_pages(self, urls: str, __user__: Optional[dict] = None, __event_emitter__: Any = None) -> str:
        """
        Read the main text of web pages, PDFs or Office files as Markdown, up to 20 at once.
        :param urls: One or more full URLs, separated by spaces, commas or new lines.
        :return: JSON with each page's url, title, published date and text.
        """
        key = self._key(__user__)
        if not key:
            return GET_KEY
        wanted = list(dict.fromkeys(u for u in re.split(r"[\s,]+", urls or "") if u.startswith(("http://", "https://"))))[:20]
        if not wanted:
            return "Give at least one full URL starting with http:// or https://."
        await self._status(__event_emitter__, f"Reading {len(wanted)} page(s)")
        try:
            data = (await asyncio.to_thread(_call, "POST", "/v1/extract", key, None, {"urls": wanted, "format": "markdown"})).get("data") or {}
        except RuntimeError as error:
            await self._status(__event_emitter__, "Could not read the pages", True)
            return str(error)
        pages = []
        for page in data.get("results") or []:
            if page.get("status") != "ok":
                pages.append({"url": page.get("url"), "could_not_read": page.get("reason") or page.get("status")})
                continue
            text = (page.get("text") or "")[: self.valves.page_chars]
            pages.append({k: v for k, v in {"url": page.get("url"), "title": page.get("title"), "published": page.get("published"), "text": text}.items() if v})
            await self._source(__event_emitter__, page.get("title") or "", page.get("url") or "", text[:500])
        await self._status(__event_emitter__, f"Read {sum(1 for p in pages if 'text' in p)} of {len(wanted)} page(s)", True)
        return json.dumps(pages, ensure_ascii=False)

    async def find_data_lists(self, words: str, __event_emitter__: Any = None) -> str:
        """
        Find ready public data lists (companies, permits, tenders, bank failures, crowdfunding raises and more) by words, with row counts and prices. No key needed.
        :param words: What the list is about, for example "bank failures texas".
        :return: JSON list of matching lists with page, title, rows and price in USD.
        """
        try:
            found = (await asyncio.to_thread(_call, "GET", "/v1/data/lists/search", "", {"q": words, "limit": 10})).get("lists") or []
        except RuntimeError as error:
            return str(error)
        return json.dumps([{**{k: item.get(k) for k in ("page", "title", "rows", "price_usd")}, "url": "https://specstream.ai" + (item.get("page") or "")} for item in found], ensure_ascii=False)

    async def read_data_list_sample(self, page: str, __event_emitter__: Any = None) -> str:
        """
        Read the 10 newest rows of a public data list, each with its source URL. No key needed.
        :param page: The list's page, for example "/data/bank-failures/state/texas".
        :return: JSON with the list's title, total rows and its newest rows.
        """
        page = page if page.startswith("/data/") else "/data/" + page.strip("/")
        try:
            reply = await asyncio.to_thread(_call, "GET", "/v1/data/lists/sample", "", {"page": page})
        except RuntimeError as error:
            return str(error)
        columns = reply.get("columns") or []
        rows = [{c: ("" if row.get(c) is None else row.get(c)) for c in columns} for row in reply.get("rows") or []]
        for row in rows:
            await self._source(__event_emitter__, reply.get("title") or page, row.get("Source") or "", json.dumps(row, ensure_ascii=False))
        return json.dumps({"title": reply.get("title"), "total_rows": reply.get("total_rows"), "page": "https://specstream.ai" + page, "rows": rows}, ensure_ascii=False)
