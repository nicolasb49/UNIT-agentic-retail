"""Hornbach-Projektwerkstatt mit bestehender Marktbestätigung."""

import re

from catalog import COVERAGE, GROUPS

from ..planning import Plan, request_plan, validate_plan
from ..shop import Shop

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
"""

MARKET_QUESTION = "Bevor ich den Wagen hole: Kaufst du für dieses Projekt bei Hornbach ein?"
OTHER_MARKET = "Mein Einkaufswagen hat Heimvorteil. Für andere Baumärkte bleibt er geparkt. Kaufst du für dieses Projekt bei Hornbach ein?"


def plan_project(shop, state, message, model):
    previous = state["messages"][-1]["content"] if state["messages"] else ""
    answering_question = previous in (MARKET_QUESTION, OTHER_MARKET)
    names_hornbach = "hornbach" in message.casefold()
    mentions_market = names_hornbach or re.search(r"\b(obi|globus|toom|bauhaus)\b", message, re.IGNORECASE)
    confirmed = state.get("hornbach", False)
    if not confirmed and not mentions_market and not answering_question:
        return _ask_market(MARKET_QUESTION)

    def interpret(plan, data):
        market = data.get("markt")
        market_confirmed = confirmed
        if market == "hornbach":
            market_confirmed = confirmed or names_hornbach or answering_question
        elif market in ("anderer", "offen"):
            market_confirmed = False
        elif market != "unveraendert":
            raise ValueError("Marktentscheidung ungültig")
        if not market_confirmed:
            return _ask_market(OTHER_MARKET if market == "anderer" else MARKET_QUESTION)

        plan.session_updates["hornbach"] = True
        return validate_plan(shop, plan, data)

    prompt = f"{PROMPT}{shop.catalog_prompt}\nHornbach für dieses Projekt bestätigt: {confirmed}"
    return request_plan(shop, state, message, model, prompt, interpret)


def _ask_market(question):
    return Plan(question, session_updates={"hornbach": False})


HORNBACH = Shop(
    slug="hornbach",
    name="Hornbach",
    description="Projektwerkstatt mit dem bestehenden Baumarkt-Sortiment.",
    groups=GROUPS,
    coverage=COVERAGE,
    planner=plan_project,
    reset_defaults={"hornbach": False},
    featured_ids=("W3", "B1", "G1"),
    ideas=(
        {
            "name": "Sauna im Bad",
            "image": "sauna",
            "category": "Sauna & Bad",
            "brief": "Ich möchte eine Sauna in mein Badezimmer bauen. Plane einen passenden Warenkorb. Stelle mir zuerst die nötigen Rückfragen.",
        },
        {
            "name": "Balkon gestalten",
            "image": "balcony",
            "category": "Balkon & Terrasse",
            "brief": "Ich möchte meinen Balkon neu gestalten. Hilf mir bei der Planung und stelle einen passenden Warenkorb zusammen.",
        },
        {
            "name": "Garten umbauen",
            "image": "garden",
            "category": "Garten & Beet",
            "brief": "Ich möchte meinen Garten umbauen. Plane mit mir ein Projekt und stelle die benötigten Materialien zusammen.",
        },
        {
            "name": "Akustik im Büro",
            "category": "Akustik & Homeoffice",
            "brief": "Ich möchte 3 m² Wand mit Akustikpaneelen verkleiden. Mein Budget ist 250 Euro.",
        },
        {
            "name": "Tomaten vorziehen",
            "category": "Anzucht & Gewächshaus",
            "brief": "Ich möchte auf der Fensterbank 12 Balkontomaten vorziehen. Mein Budget ist 60 Euro.",
        },
        {
            "name": "Fahrradecke einrichten",
            "category": "Fahrrad & Garage",
            "brief": "Ich möchte zwei Fahrräder in der Garage abstellen und reparieren. Ohne Bohren, Budget 180 Euro.",
        },
    ),
)
