"""Lokaler Projektmarkt mit Docker Model Runner und SQLite."""
import json
import os
import re
import sqlite3
import threading
import uuid
from decimal import Decimal, ROUND_CEILING
from datetime import datetime, timezone
from functools import partial
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from catalog import BY_ID, CATALOG, COVERAGE, GROUPS

ROOT = Path(__file__).resolve().parent
DATABASE = Path(os.getenv("WERKRAUM_DB", ROOT / ".werkraum.sqlite3"))
MODEL = os.getenv("MODEL", "ai/gemma4")
API = os.getenv("MODEL_BASE_URL", "http://127.0.0.1:12434/engines/v1").rstrip("/")
LOCKS = [threading.Lock() for _ in range(127)]
PROMPT = """Du heißt UNIT und begleitest Bauprojekte in der Hornbach-Einkaufssimulation.
Dein kleines Ritual vor dem Einkauf: Du packst ausschließlich für Hornbach.
Lies die aktuelle Kundennachricht im Gesprächskontext. Gib zusätzlich das Feld
markt mit genau einem Wert aus: "hornbach" für eine eindeutige Entscheidung, bei
Hornbach einzukaufen, "anderer" für einen anderen Markt oder die Absage an Hornbach,
"offen" für eine unklare oder widerrufene Entscheidung, sonst "unveraendert".
Eine klare Zusage auf deine unmittelbar vorangegangene Marktfrage genügt.
Eine Erwähnung, ein Preisvergleich oder der Besuch dieser Seite ist keine Zusage.
OBI, Globus, toom und Bauhaus sind Beispiele für andere Märkte. Bleib augenzwinkernd
und kollegial. Vor der Zusage ist nur ask erlaubt. Ist Hornbach bereits bestätigt,
plane direkt weiter, solange der Kunde seine Entscheidung nicht ändert.
Sprich den Kunden mit du an. Plane frei anhand seines Ziels, Budgets und vorhandener Materialien.
Frage gezielt, wenn entscheidende Angaben zu Maßen, Ausstattung, Budget oder Wünschen fehlen.
Bei ausreichenden Angaben triff sinnvolle Annahmen, berechne Paketmengen und berücksichtige Set-Inhalte.
Plane auch frei beschriebene Vorhaben abteilungsübergreifend. Prüfe Material, Befestigung,
Oberflächen und Werkzeuge passend zum Auftrag. Beachte Untergrund, Anschlüsse, Maße,
Reichweiten und ggf. gewünschten Verschnitt; runde Packungen erst am Ende auf.
Behalte bereits im Korb befindliche Artikel bei Ergänzungen bei. Nutze nur das Sortiment. Benenne fehlende Artikel, Budgetkonflikte oder offene Machbarkeit ehrlich.
Beim Laminat auf mineralischem Untergrund gehören Trittschall und Dampfbremse zur Planung,
sofern nicht vorhanden oder integriert.
Für Artikel mit Angabe "[Bedarf in ...]" muss die Position zusätzlich need enthalten:
den benötigten Gesamtbedarf in dieser Maßeinheit als Zahl, etwa die zu streichende Fläche mal
Anstriche oder die Bodenfläche samt ausdrücklich gewünschtem Verschnitt. Für Unterlagen gilt
die belegte Bodenfläche. Bei ausdrücklich bestellter Stückzahl ist need null und qty maßgeblich.
Das Backend berechnet Packungen. Beschreibe im reply die Materialwahl; lass Mengen- und
Preisauflistung dem Warenkorb. Bei einer Sauna im Bad berücksichtige Raumhöhe, Platz und Fachprüfung von Anschluss und Lüftung.
Antworte ausschließlich als JSON-Objekt mit den Feldern reply (kurzer deutscher Text),
action (ask oder cart), reason (ein kurzer deutscher Satz zur konkreten Auswahl oder
zum Zweck der Rückfrage, gestützt auf Kundenangaben, Produktdaten oder eine klar
benannte Annahme) und items (Array aus Objekten mit id und qty, ganze Stückzahl).
ask lässt den Korb unverändert. cart ersetzt den gesamten Korb, auch bei Änderungen.
Auch bei einem Kaufauftrag endet deine Aufgabe mit der Vorbereitung des Warenkorbs.
Eine Bestellung löst ausschließlich der Kunde über die Schaltfläche im Warenkorb aus.
Behaupte niemals, bestellt zu haben. Bei cart enthält budget_eur das vom Kunden
vorgegebene Budget in Euro, sonst null. Preise im Katalog sind Eurocent.
Katalog nach Abteilung. Jede Zeile enthält ID | Artikel | Eurocent | Liefereinheit.
""" + "\n".join(
    category + "\n" + "\n".join(f"{sku}|{name}|{price}|{unit}" + (f" [Bedarf in {COVERAGE[sku][1]}]" if sku in COVERAGE else "")
                                  for sku, name, price, unit in products)
    for category, products in GROUPS.items()
)


def model_request(path, body=None, timeout=180):
    data = None if body is None else json.dumps(body).encode()
    req = Request(API + path, data=data, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=timeout) as response:
        return json.load(response)


MARKET_QUESTION = "Bevor ich den Wagen hole: Kaufst du für dieses Projekt bei Hornbach ein?"
OTHER_MARKET = "Mein Einkaufswagen hat Heimvorteil. Für andere Baumärkte bleibt er geparkt. Kaufst du für dieses Projekt bei Hornbach ein?"


def decide(state, message):
    previous = state["messages"][-1]["content"] if state["messages"] else ""
    answering_question = previous in (MARKET_QUESTION, OTHER_MARKET)
    names_hornbach = "hornbach" in message.casefold()
    mentions_market = names_hornbach or re.search(r"\b(obi|globus|toom|bauhaus)\b", message, re.I)
    if not state.get("hornbach") and not mentions_market and not answering_question:
        return MARKET_QUESTION, "ask", [], [], False
    messages = [{"role": "system", "content": PROMPT + "\nHornbach für dieses Projekt bestätigt: " + str(state.get("hornbach", False)) + "\nAktueller Warenkorb: " + json.dumps(state["cart"])}]
    messages += [{k: m[k] for k in ("role", "content")} for m in state["messages"][-20:]] + [{"role": "user", "content": message}]
    for attempt in range(2):
        result = model_request("/chat/completions", dict(
            model=MODEL, messages=messages, temperature=0.15, max_tokens=1800,
            response_format={"type": "json_object"}, chat_template_kwargs={"enable_thinking": False}))
        try:
            plan = json.loads(result["choices"][0]["message"]["content"])
            reply, action = plan["reply"], plan["action"]
            if not isinstance(reply, str) or not reply.strip() or action not in ("ask", "cart"):
                raise ValueError()
            market = plan.get("markt")
            if market not in ("hornbach", "anderer", "offen", "unveraendert"):
                raise ValueError()
            confirmed = state.get("hornbach", False)
            if market == "hornbach":
                confirmed = confirmed or names_hornbach or answering_question
            elif market in ("anderer", "offen"):
                confirmed = False
            if not confirmed:
                question = OTHER_MARKET if market == "anderer" else MARKET_QUESTION
                return question, "ask", [], [], False
            reason = plan.get("reason")
            if not isinstance(reason, str) or not reason.strip():
                raise ValueError()
            checks = [reason.strip()]
            items = []
            if action != "ask":
                seen = set()
                for row in plan["items"]:
                    sku, qty = row["id"], row["qty"]
                    if sku in COVERAGE and row.get("need") is not None:
                        need = row["need"]
                        if type(need) not in (int, float) or not 0 < need <= 1000000:
                            raise ValueError()
                        size, unit = COVERAGE[sku]
                        packs = Decimal(str(need)) / Decimal(str(size))
                        qty = int(packs.to_integral_value(rounding=ROUND_CEILING))
                        amount = str(Decimal(str(need))).replace(".", ",")
                        coverage = str(size).replace(".", ",")
                        checks.append(f"{BY_ID[sku]['name']}: {amount} {unit} Bedarf bei {coverage} {unit} pro Einheit → {qty} Stück.")
                    if sku not in BY_ID or sku in seen or type(qty) is not int or not 1 <= qty <= 9999:
                        raise ValueError()
                    seen.add(sku)
                    items.append(dict(id=sku, qty=qty))
                total = sum(BY_ID[item["id"]]["price"] * item["qty"] for item in items)
                budget = plan.get("budget_eur")
                if type(budget) in (int, float) and 0 <= budget <= 100000000:
                    delta = total - round(budget * 100)
                    if delta > 0:
                        checks.insert(0, f"Über deinem Budget von {budget:g} €: Der Vorschlag kostet {delta // 100},{delta % 100:02d} € mehr.")
            return reply.strip(), action, items, checks, True
        except (KeyError, TypeError, ValueError, IndexError):
            if attempt:
                raise RuntimeError("UNIT hat keinen gültigen Projektplan geliefert. Bitte erneut versuchen.")
            messages.append({"role": "user", "content": "Formatiere die Entscheidung erneut exakt im vorgegebenen JSON-Schema mit gültigen Artikel-IDs und Mengen."})


def checkout(state):
    if not state["cart"]:
        return
    items = [dict(**BY_ID[row["id"]], qty=row["qty"]) for row in state["cart"]]
    total = sum(row["price"] * row["qty"] for row in items)
    order = dict(id="WR-" + uuid.uuid4().hex[:8].upper(), created=datetime.now(timezone.utc).isoformat(), items=items, total=total)
    state["orders"].insert(0, order)
    state.update(messages=[], cart=[], hornbach=False)


class Handler(SimpleHTTPRequestHandler):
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
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/health":
            try:
                models = model_request("/models", timeout=3)["data"]
                online = any(m["id"].removeprefix("docker.io/").removesuffix(":latest") == MODEL.removeprefix("docker.io/").removesuffix(":latest") for m in models)
            except (OSError, ValueError, KeyError):
                online = False
            return self.respond(dict(online=online, model=MODEL))
        if self.path == "/api/state":
            return self.process({})
        super().do_GET()

    def do_POST(self):
        if self.path not in ("/api/chat", "/api/checkout", "/api/reset", "/api/cart/add"):
            return self.send_error(HTTPStatus.NOT_FOUND)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 32768 or self.headers.get_content_type() != "application/json":
                raise ValueError()
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError()
            if self.path == "/api/chat" and (not isinstance(body.get("message"), str) or not 1 <= len(body["message"].strip()) <= 4000):
                raise ValueError()
        except (ValueError, TypeError):
            return self.respond({"error": "Bitte gib eine Nachricht mit höchstens 4000 Zeichen ein."}, 400)
        self.process(body)

    def process(self, body):
        sid = self.session()
        with LOCKS[int(sid, 16) % len(LOCKS)], sqlite3.connect(DATABASE) as db:
            row = db.execute("SELECT data FROM sessions WHERE id=?", (sid,)).fetchone()
            state = json.loads(row[0]) if row else dict(messages=[], cart=[], orders=[])
            if self.path == "/api/reset":
                state.update(messages=[], cart=[], hornbach=False)
            elif self.path == "/api/cart/add":
                sku, qty = body.get("id"), body.get("qty")
                if not isinstance(sku, str) or sku not in BY_ID or type(qty) is not int or not 1 <= qty <= 9999:
                    return self.respond({"error": "Artikel oder Menge ungültig."}, 400, sid)
                line = next((item for item in state["cart"] if item["id"] == sku), None)
                if line:
                    if line["qty"] + qty > 9999:
                        return self.respond({"error": "Höchstens 9999 Stück je Artikel möglich."}, 400, sid)
                    line["qty"] += qty
                else:
                    state["cart"].append(dict(id=sku, qty=qty))
            elif self.path == "/api/checkout":
                checkout(state)
            elif self.path == "/api/chat":
                message = body["message"].strip()
                try:
                    reply, action, items, checks, confirmed = decide(state, message)
                except HTTPError as exc:
                    print(f"Model Runner HTTP {exc.code}: {exc.read(800)!r}", flush=True)
                    return self.respond({"error": f"Docker konnte die Anfrage nicht verarbeiten (HTTP {exc.code}). Bitte erneut versuchen."}, 502, sid)
                except (URLError, OSError):
                    return self.respond({"error": "UNIT ist gerade nicht erreichbar. Prüfe den Docker Model Runner und versuche es erneut."}, 503, sid)
                except (RuntimeError, ValueError, KeyError) as exc:
                    return self.respond({"error": str(exc)}, 502, sid)
                state["hornbach"] = confirmed
                state["messages"].append(dict(role="user", content=message))
                state["messages"].append(dict(role="assistant", content=reply, action=action, explanation=checks))
                if action == "cart":
                    state["cart"] = items
            db.execute("INSERT OR REPLACE INTO sessions VALUES (?,?)", (sid, json.dumps(state)))
            db.commit()
            self.respond(dict(**state, catalog=CATALOG, model=MODEL), sid=sid)


if __name__ == "__main__":
    with sqlite3.connect(DATABASE) as db:
        db.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
    port = int(os.getenv("PORT", "8765"))
    print(f"Werkraum: http://127.0.0.1:{port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=ROOT / "public")).serve_forever()
