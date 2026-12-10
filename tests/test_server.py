"""HTTP-Regressionstests mit temporärer SQLite-Datei und lokalem Modell-Stub."""

import json
import os
import sqlite3
import threading
import unittest
import uuid
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from http.cookiejar import CookieJar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

from server import make_server
from werkraum.config import ROOT, Settings
from werkraum.shops import HORNBACH, SHOPS

BY_ID = HORNBACH.by_id
CATALOG = HORNBACH.catalog


@contextmanager
def serve(server):
    with server:
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


class FakeModelHandler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path != "/engines/v1/models":
            return self.send_error(404)
        self.respond(200, self.server.models)

    def do_POST(self):
        if self.path != "/engines/v1/chat/completions":
            return self.send_error(404)
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(request)
        if self.server.plans:
            status, content = self.server.plans.popleft()
            if status == 200:
                content = {"choices": [{"message": {"content": json.dumps(content)}}]}
            self.respond(status, content)
        else:
            self.respond(500, {"error": "Kein Modellplan für diesen Test"})


class CatalogTests(unittest.TestCase):
    def test_skus_are_unique_and_coverage_references_products(self):
        for shop in SHOPS.values():
            with self.subTest(shop=shop.slug):
                self.assertEqual(len(shop.by_id), len(shop.catalog))
                self.assertTrue(set(shop.featured_ids).issubset(shop.by_id))
                for sku, (size, unit) in shop.coverage.items():
                    self.assertIn(sku, shop.by_id)
                    self.assertGreater(size, 0)
                    self.assertTrue(unit)


class SettingsTests(unittest.TestCase):
    def test_defaults(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings.from_env()
        self.assertEqual(settings.database, ROOT / ".werkraum.sqlite3")
        self.assertEqual(settings.model_base_url, "http://127.0.0.1:12434/engines/v1")
        self.assertEqual((settings.port, settings.model), (8765, "ai/gemma4"))
        self.assertEqual(settings.host, "127.0.0.1")

    def test_environment_overrides(self):
        env = {
            "HOST": "0.0.0.0",
            "PORT": "0",
            "MODEL": "test/model",
            "MODEL_BASE_URL": "http://127.0.0.1:1000/v1",
            "WERKRAUM_DB": "local/test.sqlite",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = Settings.from_env()
        self.assertEqual(
            settings,
            Settings(0, "test/model", "http://127.0.0.1:1000/v1", Path("local/test.sqlite"), "0.0.0.0"),
        )

    def test_invalid_host(self):
        with patch.dict(os.environ, {"HOST": " "}, clear=True), self.assertRaisesRegex(ValueError, "HOST"):
            Settings.from_env()

    def test_invalid_port(self):
        for port in ("abc", "-1", "65536"):
            with (
                self.subTest(port=port),
                patch.dict(os.environ, {"PORT": port}),
                self.assertRaisesRegex(ValueError, "PORT"),
            ):
                Settings.from_env()


class ServerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.database = Path(temp.name) / "test.sqlite3"
        self.model = ThreadingHTTPServer(("127.0.0.1", 0), FakeModelHandler)
        self.model.models = {"data": [{"id": "docker.io/test/model:latest"}]}
        self.model.plans = deque()
        self.model.requests = []
        model_url = self.start(self.model)
        self.app = make_server(Settings(0, "test/model", model_url + "/engines/v1/", self.database))
        self.base_url = self.start(self.app)
        self.browser = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def start(self, server):
        running = serve(server)
        url = running.__enter__()
        self.addCleanup(running.__exit__, None, None, None)
        return url

    def request(self, path, body=None, raw=None, headers=None, browser=None):
        headers = dict(headers or {})
        if body is not None:
            raw = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = Request(self.base_url + path, data=raw, headers=headers)
        try:
            response = (browser or self.browser).open(request, timeout=5)
        except HTTPError as exc:
            response = exc
        with response:
            payload = response.read()
            if response.headers.get_content_type() == "application/json":
                payload = json.loads(payload)
            return response.status, response.headers, payload

    def state(self):
        status, _, state = self.request("/api/state")
        self.assertEqual(status, 200)
        return state

    def post(self, path, body, expected_status=200):
        status, _, result = self.request(path, body)
        self.assertEqual(status, expected_status)
        return result

    def queue_plan(self, **fields):
        plan = {
            "reply": "Ein Vorschlag für dein Projekt.",
            "action": "cart",
            "markt": "hornbach",
            "reason": "Für den Boden.",
        }
        plan.update(fields)
        self.model.plans.append((200, plan))

    def test_frontend_and_health(self):
        for path, snippet in {
            "/": b"Welchen Shop",
            "/shop-selection.css": b"focus-visible",
            "/shops/hornbach/": b"Hornbach",
            "/shops/demo/": b"Demo-Baumarkt",
            "/app.js": b"fetch('api/'",
            "/style.css": b".studio",
            "/sauna.svg": b"<svg",
            "/balcony.svg": b"<svg",
            "/garden.svg": b"<svg",
        }.items():
            with self.subTest(path=path):
                status, _, document = self.request(path)
                self.assertEqual(status, 200)
                self.assertIn(snippet, document)
        status, _, health = self.request("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(health, {"online": True, "model": "test/model"})
        self.model.models = {"data": [{"id": "different/model"}]}
        self.assertFalse(self.request("/api/health")[2]["online"])
        self.model.models = {"data": [{"id": None}]}
        self.assertFalse(self.request("/api/health")[2]["online"])

    def test_shop_selection_links_and_unknown_shop(self):
        _, _, selection = self.request("/")
        for shop in SHOPS.values():
            with self.subTest(shop=shop.slug):
                self.assertIn(f'href="{shop.path}"'.encode(), selection)
                self.assertIn(b'href="/">Shop wechseln', self.request(shop.path)[2])
                self.assertEqual(self.request(shop.path.rstrip("/"))[2], self.request(shop.path)[2])
        self.assertEqual(self.request("/index.html")[2], self.request(HORNBACH.path)[2])
        self.assertEqual(self.request("/shops/unbekannt/")[0], 404)
        self.assertEqual(self.request("/shops/unbekannt/api/state")[0], 404)
        self.assertEqual(self.request("/shops/unbekannt/api/cart/add", {"id": "B1", "qty": 1})[0], 404)

    def test_demo_shop_uses_its_own_planner_catalog_and_session(self):
        hornbach = "/shops/hornbach/api"
        demo = "/shops/demo/api"
        self.post(hornbach + "/cart/add", {"id": "B1", "qty": 1})
        self.post(hornbach + "/chat", {"message": "Balkon gestalten"})
        self.assertEqual(self.model.requests, [])
        demo_state = self.request(demo + "/state")[2]
        self.assertEqual(demo_state["catalog"], SHOPS["demo"].catalog)
        self.assertEqual((demo_state["cart"], demo_state["messages"], demo_state["orders"]), ([], [], []))
        self.post(demo + "/cart/add", {"id": "B1", "qty": 1}, 400)
        self.post(hornbach + "/cart/add", {"id": "DM1", "qty": 1}, 400)

        model_plan = {"reply": "Ich plane die Farbe ein.", "action": "cart", "reason": "Für die Wand."}
        invalid = dict(model_plan, items=[{"id": "B1", "qty": 1}])
        valid = dict(model_plan, items=[{"id": "DM1", "qty": 1, "need": 25}])
        self.model.plans.extend(((200, invalid), (200, valid)))
        planned = self.post(demo + "/chat", {"message": "25 m² Wandfläche weiß streichen"})
        self.assertEqual(planned["cart"], [{"id": "DM1", "qty": 2}])
        self.assertNotIn("hornbach", planned)
        self.assertEqual(len(self.model.requests), 2)
        prompt = self.model.requests[0]["messages"][0]["content"]
        self.assertIn("DM1|Kreidefarbe Muschelweiß", prompt)
        self.assertNotIn("Hornbach", prompt)
        self.assertNotIn("Klickfliesen Akazie", prompt)

        receipt = self.post(demo + "/checkout", {})
        self.assertEqual(receipt["orders"][0]["total"], 4380)
        self.assertEqual(receipt["cart"], [])
        self.assertEqual(self.post(demo + "/reset", {})["orders"], receipt["orders"])
        original = self.request(hornbach + "/state")[2]
        self.assertEqual(original["cart"], [{"id": "B1", "qty": 1}])
        self.assertEqual(len(original["messages"]), 2)
        self.assertEqual(original["orders"], [])
        self.assertEqual(original, self.state())

    def test_cart_checkout_reset_and_session_isolation(self):
        status, headers, initial = self.request("/api/state")
        self.assertEqual(status, 200)
        self.assertEqual(initial["catalog"], CATALOG)
        self.assertIn("HttpOnly; SameSite=Strict", headers["Set-Cookie"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.post("/api/cart/add", {"id": "B1", "qty": 2})
        cart = self.post("/api/cart/add", {"id": "B1", "qty": 1})
        self.assertEqual(cart["cart"], [{"id": "B1", "qty": 3}])
        isolated = self.request("/api/state", browser=build_opener(ProxyHandler({})))[2]
        self.assertEqual(isolated["cart"], [])
        receipt = self.post("/api/checkout", {})
        self.assertEqual(receipt["cart"], [])
        self.assertEqual(receipt["messages"], [])
        order = receipt["orders"][0]
        self.assertEqual(order["items"], [dict(**BY_ID["B1"], qty=3)])
        self.assertEqual(order["total"], 3 * BY_ID["B1"]["price"])
        self.assertEqual(self.post("/api/checkout", {})["orders"], [order])
        self.post("/api/cart/add", {"id": "B2", "qty": 1})
        self.post("/api/chat", {"message": "Balkon gestalten"})
        reset = self.post("/api/reset", {})
        self.assertEqual((reset["cart"], reset["messages"], reset["hornbach"]), ([], [], False))
        self.assertEqual(self.state()["orders"], [order])

    def test_invalid_requests_preserve_cart(self):
        self.post("/api/cart/add", {"id": "B1", "qty": 9999})
        for item in ({"id": "B1", "qty": 1}, {"id": "B1", "qty": True}, {"id": "x", "qty": 1}):
            with self.subTest(item=item):
                self.assertIn("error", self.post("/api/cart/add", item, 400))
        for message in (" ", "x" * 4001, 123):
            with self.subTest(message_type=type(message)):
                self.post("/api/chat", {"message": message}, 400)
        for raw in (b"{", b"[]", b"x" * 32769):
            status, _, error = self.request("/api/chat", raw=raw, headers={"Content-Type": "application/json"})
            self.assertEqual(status, 400)
            self.assertIn("error", error)
        self.assertEqual(self.request("/api/chat", raw=b"{}")[0], 400)
        self.assertEqual(self.request("/api/missing", body={})[0], 404)
        self.assertEqual(self.state()["cart"], [{"id": "B1", "qty": 9999}])

    def test_concurrent_cart_additions_to_the_same_session(self):
        _, headers, _ = self.request("/api/state")
        session_cookie = headers["Set-Cookie"].split(";", 1)[0]

        def add_one():
            return self.request(
                "/api/cart/add",
                {"id": "B1", "qty": 1},
                headers={"Cookie": session_cookie},
                browser=build_opener(ProxyHandler({})),
            )[0]

        with ThreadPoolExecutor(max_workers=4) as executor:
            requests = [executor.submit(add_one) for _ in range(8)]
            self.assertEqual([request.result() for request in requests], [200] * len(requests))
        self.assertEqual(self.state()["cart"], [{"id": "B1", "qty": len(requests)}])

    def test_chat_gates_market_and_calculates_cart_without_ordering(self):
        self.post("/api/cart/add", {"id": "G2", "qty": 1})
        initial = self.post("/api/chat", {"message": "  Balkon gestalten  "})
        self.assertEqual(initial["messages"][0]["content"], "Balkon gestalten")
        self.assertEqual(initial["messages"][-1]["action"], "ask")
        self.assertEqual(self.model.requests, [])
        self.queue_plan(markt="anderer", items=[])
        refused = self.post("/api/chat", {"message": "Lieber OBI"})
        self.assertFalse(refused["hornbach"])
        self.assertEqual(refused["cart"], initial["cart"])
        self.assertIn("andere Baumärkte", refused["messages"][-1]["content"])

        self.queue_plan(items=[{"id": "B1", "qty": 1, "need": 2.25}], budget_eur=100)
        planned = self.post("/api/chat", {"message": "Ja, doch bei Hornbach"})
        self.assertTrue(planned["hornbach"])
        self.assertEqual(planned["cart"], [{"id": "B1", "qty": 3}])
        self.assertEqual(planned["orders"], [])
        explanation = planned["messages"][-1]["explanation"]
        self.assertIn("4,70 €", explanation[0])
        self.assertIn("2,25 m²", explanation[-1])
        request = self.model.requests[-1]
        self.assertEqual(request["model"], "test/model")
        self.assertEqual(request["response_format"], {"type": "json_object"})
        self.assertIn(BY_ID["B1"]["name"], request["messages"][0]["content"])
        self.assertEqual(request["messages"][1]["content"], "Balkon gestalten")

        self.queue_plan(markt="unveraendert", action="ask")
        question = self.post("/api/chat", {"message": "Und ein Sichtschutz?"})
        self.assertEqual(question["cart"], planned["cart"])
        self.assertEqual(question["messages"][-1]["action"], "ask")

    def test_invalid_model_plans_retry_and_leave_session_unchanged(self):
        before = self.post("/api/chat", {"message": "Balkon gestalten"})
        self.queue_plan(items=[{"id": "unknown", "qty": 1}])
        self.queue_plan(items=[{"id": "B1", "qty": 1}, {"id": "B1", "qty": 1}])
        failure = self.post("/api/chat", {"message": "Ja, bei Hornbach"}, 502)
        self.assertIn("keinen gültigen Projektplan", failure["error"])
        self.assertIn("JSON-Schema", self.model.requests[-1]["messages"][-1]["content"])
        self.assertEqual(len(self.model.requests), 2)
        self.assertEqual(self.state(), before)
        self.queue_plan(items=[{"id": "B1", "qty": 0}])
        self.queue_plan(items=[{"id": "B1", "qty": 2}])
        recovered = self.post("/api/chat", {"message": "Ja, bei Hornbach"})
        self.assertEqual(recovered["cart"], [{"id": "B1", "qty": 2}])

    def test_model_errors_are_reported_without_upstream_response_body(self):
        before = self.post("/api/chat", {"message": "Balkon gestalten"})
        self.model.plans.append((422, {"error": "Interne Fehlermeldung"}))
        upstream_error = self.post("/api/chat", {"message": "Ja"}, 502)
        self.assertIn("422", upstream_error["error"])
        self.assertNotIn("Interne Fehlermeldung", upstream_error["error"])

        with patch("werkraum.model.urlopen", side_effect=URLError("offline")):
            self.assertFalse(self.request("/api/health")[2]["online"])
            unavailable = self.post("/api/chat", {"message": "Ja"}, 503)
        self.assertIn("nicht erreichbar", unavailable["error"])
        self.assertEqual(self.state(), before)

    def test_legacy_session_data_is_read_without_migration(self):
        sid = uuid.uuid4().hex
        state = {"messages": [], "cart": [{"id": "B2", "qty": 2}], "orders": []}
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT INTO sessions VALUES (?, ?)", (sid, json.dumps(state)))
        status, _, loaded = self.request("/shops/hornbach/api/state", headers={"Cookie": f"werkraum={sid}"})
        self.assertEqual(status, 200)
        self.assertEqual(loaded, dict(**state, catalog=CATALOG, model="test/model"))
        status, _, checked_out = self.request("/api/checkout", {}, headers={"Cookie": f"werkraum={sid}"})
        self.assertEqual(status, 200)
        self.assertEqual(checked_out["orders"][0]["total"], BY_ID["B2"]["price"] * 2)

    def test_database_failure_returns_json_without_sqlite_details(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("DROP TABLE sessions")
        status, _, result = self.request("/api/state")
        self.assertEqual(status, 500)
        self.assertIn("Sitzung", result["error"])
        self.assertNotIn("no such table", result["error"])
