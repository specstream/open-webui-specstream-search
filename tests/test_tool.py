"""Runs the Tool the way Open WebUI calls it: against a local stub of the API's reply shapes
(null answer, null titles and dates, a page that could not be read), then live on the no key routes.

    pip install pydantic && python -m unittest discover tests
"""

import asyncio
import importlib
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
SEEN = {}


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        SEEN["get"] = self.path
        if self.headers.get("Authorization") != "Bearer test_key":
            return self.send(402, {"error": "PAYMENT-SIGNATURE header is required"})
        self.send(200, {"data": {"request_id": "r", "query": "q", "took_ms": 700, "price_usd": 0.001,
                                 "answer": None,
                                 "sources": [{"url": "https://example.org/a", "title": "A", "snippet": "s", "published": None},
                                             {"url": "https://example.org/b", "title": "B", "snippet": "", "published": "2026-11-30"}]}})

    def do_POST(self):
        SEEN["post"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send(200, {"data": {"request_id": "r", "took_ms": 900, "price_usd": 0.0008, "results": [
            {"url": "https://example.org/a", "status": "ok", "title": None, "text": "# A\n\nBody", "published": None},
            {"url": "https://example.org/x", "status": "blocked", "reason": "the site refused", "title": None, "text": "", "published": None}]}})


def run(coro):
    return asyncio.run(coro)


class ToolTest(unittest.TestCase):
    def load(self, base):
        os.environ["SPECSTREAM_API_BASE"] = base
        sys.modules.pop("specstream_search_tool", None)
        return importlib.import_module("specstream_search_tool").Tools()

    def test_stub(self):
        server = HTTPServer(("127.0.0.1", 0), Stub)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        tools = self.load(f"http://127.0.0.1:{server.server_port}")
        events = []

        async def emit(event):
            events.append(event)

        self.assertIn("Valves", run(tools.search_web("q", __user__={}, __event_emitter__=emit)))
        tools.valves.api_key = "test_key"
        found = json.loads(run(tools.search_web("eu ai act", __user__={"valves": tools.UserValves()}, __event_emitter__=emit)))
        self.assertIsNone(found["answer"])
        self.assertEqual(found["results"][0], {"title": "A", "url": "https://example.org/a", "snippet": "s"})
        self.assertIn("speed=fast", SEEN["get"])
        self.assertEqual(sum(1 for e in events if e["type"] == "citation"), 2)
        pages = json.loads(run(tools.read_pages("https://example.org/a, https://example.org/x https://example.org/a not-a-url")))
        self.assertEqual(SEEN["post"]["urls"], ["https://example.org/a", "https://example.org/x"])
        self.assertEqual(pages[0], {"url": "https://example.org/a", "text": "# A\n\nBody"})
        self.assertEqual(pages[1]["could_not_read"], "the site refused")
        server.shutdown()

    def test_live_no_key_routes(self):
        tools = self.load("https://api.specstream.ai")
        lists = json.loads(run(tools.find_data_lists("bank failures texas")))
        self.assertTrue(any(item["page"] == "/data/bank-failures/state/texas" for item in lists))
        sample = json.loads(run(tools.read_data_list_sample("/data/bank-failures/state/texas")))
        self.assertEqual(len(sample["rows"]), 10)
        self.assertTrue(all(row["Source"].startswith("https://") for row in sample["rows"]))
        print(f"\nlive: {sample['title']}, {sample['total_rows']:,} rows")


if __name__ == "__main__":
    unittest.main()
