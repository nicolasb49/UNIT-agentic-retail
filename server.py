"""HTTP-Einstiegspunkt für Werkraum."""

import json
import sqlite3
import uuid
from functools import partial
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from werkraum.config import ROOT, Settings
from werkraum.model import ModelClient, ModelResponseError, ModelUnavailable
from werkraum.retail import InvalidCartItem, add_item, checkout, reset_project
from werkraum.sessions import SessionStore
from werkraum.shops import HORNBACH, SHOPS
from werkraum.views import shop_page, shop_selection

POST_ROUTES = ("/api/chat", "/api/checkout", "/api/reset", "/api/cart/add")
MAX_REQUEST_BYTES = 32768
MAX_MESSAGE_LENGTH = 4000


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, sessions, model, directory):
        self.sessions = sessions
        self.model = model
        super().__init__(*args, directory=directory)

    def session(self):
        cookies = SimpleCookie()
        cookies.load(self.headers.get("Cookie", ""))
        raw = cookies.get("werkraum")
        try:
            return uuid.UUID(raw.value).hex if raw else uuid.uuid4().hex
        except ValueError:
            return uuid.uuid4().hex

    def respond(self, payload, status=200, sid=None):
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        if sid:
            self.send_header("Set-Cookie", f"werkraum={sid}; Path=/; HttpOnly; SameSite=Strict; Max-Age=2592000")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def page(self, html):
        data = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def redirect(self, path):
        self.send_response(HTTPStatus.MOVED_PERMANENTLY)
        self.send_header("Location", path)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def route(self):
        path = self.path.partition("?")[0]
        if path.startswith("/shops/"):
            slug, slash, route = path.removeprefix("/shops/").partition("/")
            return SHOPS.get(slug), slash + route
        return HORNBACH, path

    def do_GET(self):
        shop, route = self.route()
        if shop is None:
            return self.send_error(HTTPStatus.NOT_FOUND)
        if route == "/api/health":
            return self.respond({"online": self.model.is_available(), "model": self.model.name})
        if route == "/api/state":
            return self.process(shop, route, {})
        if self.path.startswith("/shops/"):
            if not route:
                return self.redirect(shop.path)
            if route == "/":
                return self.page(shop_page(shop))
            return self.send_error(HTTPStatus.NOT_FOUND)
        if route == "/":
            return self.page(shop_selection())
        if route == "/index.html":
            return self.redirect(HORNBACH.path)
        if self.command == "HEAD":
            return super().do_HEAD()
        return super().do_GET()

    do_HEAD = do_GET

    def do_POST(self):
        shop, route = self.route()
        if shop is None or route not in POST_ROUTES:
            return self.send_error(HTTPStatus.NOT_FOUND)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_REQUEST_BYTES or self.headers.get_content_type() != "application/json":
                raise ValueError()
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise TypeError()
            if route == "/api/chat":
                message = body.get("message")
                if not isinstance(message, str) or not 1 <= len(message.strip()) <= MAX_MESSAGE_LENGTH:
                    raise ValueError()
        except (ValueError, TypeError):
            return self.respond(
                {"error": f"Bitte gib eine Nachricht mit höchstens {MAX_MESSAGE_LENGTH} Zeichen ein."}, 400
            )
        self.process(shop, route, body)

    def process(self, shop, route, body):
        sid = self.session()
        namespace = None if shop is HORNBACH else shop.slug
        try:
            with self.sessions.edit(sid, namespace) as state:
                if route == "/api/reset":
                    reset_project(shop, state)
                elif route == "/api/cart/add":
                    add_item(shop, state["cart"], body.get("id"), body.get("qty"))
                elif route == "/api/checkout":
                    checkout(shop, state)
                elif route == "/api/chat":
                    self.apply_chat(shop, state, body["message"].strip())
        except InvalidCartItem as exc:
            return self.respond({"error": str(exc)}, 400, sid)
        except ModelUnavailable as exc:
            return self.respond({"error": str(exc)}, 503, sid)
        except ModelResponseError as exc:
            return self.respond({"error": str(exc)}, 502, sid)
        except (sqlite3.Error, json.JSONDecodeError) as exc:
            self.log_error("Sitzungsdaten konnten nicht verarbeitet werden (%s)", type(exc).__name__)
            return self.respond({"error": "Die Sitzung konnte nicht gespeichert oder gelesen werden."}, 500, sid)

        self.respond(dict(**state, catalog=shop.catalog, model=self.model.name), sid=sid)

    def apply_chat(self, shop, state, message):
        plan = shop.planner(shop, state, message, self.model)
        state.update(plan.session_updates)
        state["messages"].append({"role": "user", "content": message})
        state["messages"].append(
            {"role": "assistant", "content": plan.reply, "action": plan.action, "explanation": plan.explanation}
        )
        if plan.action == "cart":
            state["cart"] = plan.items


def make_server(settings):
    sessions = SessionStore(settings.database)
    sessions.initialize()
    model = ModelClient(settings.model, settings.model_base_url)
    handler = partial(Handler, sessions=sessions, model=model, directory=ROOT / "public")
    return ThreadingHTTPServer((settings.host, settings.port), handler)


def main():
    try:
        settings = Settings.from_env()
        httpd = make_server(settings)
    except (ValueError, OSError, sqlite3.Error) as exc:
        raise SystemExit(f"Werkraum konnte nicht starten. {exc}") from exc
    with httpd:
        print(f"Werkraum: http://{settings.host}:{httpd.server_port}", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
