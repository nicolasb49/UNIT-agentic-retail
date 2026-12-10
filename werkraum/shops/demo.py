"""Fiktiver Zweitshop mit eigenem Sortiment und direkter Beratung."""

from ..planning import request_plan
from ..shop import Shop

PROMPT = """Du heißt UNIT und berätst Kundinnen und Kunden im fiktiven Demo-Baumarkt.
Der Shop wurde bereits gewählt. Beginne direkt mit der Projektplanung und frage nach
Maßen, Untergrund oder Budget, wenn entscheidende Angaben fehlen. Verwende nur
Artikel aus diesem Sortiment. Benenne fehlendes Material, erfinde keine Artikelnummern
und behalte bestehende Positionen bei, wenn der Kunde nur etwas ergänzen möchte.

Antworte als JSON-Objekt mit reply (kurzer deutscher Text), action (ask oder cart),
reason (kurze Begründung), items (Liste mit id und ganzzahliger qty) und budget_eur
(Budget in Euro oder null). ask lässt den Korb unverändert. cart ersetzt den gesamten
Korb. Bei Artikeln mit [Bedarf in ...] gib zusätzlich need als Zahl in der genannten
Einheit an. Bei einer ausdrücklich gewünschten Stückzahl verwende qty und need null.
UNIT plant den Warenkorb. Nur der Kunde kann eine simulierte Bestellung auslösen.

Katalog nach Abteilung. Format ID | Artikel | Eurocent | Liefereinheit.
"""


def plan_project(shop, state, message, model):
    return request_plan(shop, state, message, model, PROMPT + shop.catalog_prompt)


DEMO = Shop(
    slug="demo",
    name="Demo-Baumarkt",
    description="Fiktiver zweiter Shop mit eigenem Sortiment für Wand, Holz und Pflanzen.",
    groups={
        "Wandgestaltung": [
            ("DM1", "Kreidefarbe Muschelweiß", 2190, "2,5 l für 18 m² je Anstrich"),
            ("DM2", "Maler-Set", 1290, "Rolle, Wanne und Abdeckfolie"),
            ("DM3", "Abdeckband", 390, "Rolle mit 25 m"),
        ],
        "Holz & Montage": [
            ("DM4", "Regalbrett Birke", 1890, "80 × 25 × 1,8 cm"),
            ("DM5", "Regalwinkel mit Befestigung", 990, "Paar für Vollziegel und Beton"),
            ("DM6", "Handschleifklotz", 690, "Stück mit zwei Schleifblättern"),
        ],
        "Pflanzen & Balkon": [
            ("DM7", "Torffreie Kräutererde", 690, "10-l-Sack"),
            ("DM8", "Balkonkasten mit Wasserreservoir", 1690, "50 cm, 8 l"),
            ("DM9", "Saatgut für Küchenkräuter", 490, "Set mit Basilikum, Petersilie und Dill"),
        ],
    },
    coverage={"DM1": (18, "m²"), "DM3": (25, "m"), "DM7": (10, "l")},
    planner=plan_project,
    featured_ids=("DM1", "DM4", "DM8"),
    ideas=(
        {
            "name": "Wand streichen",
            "category": "Wandgestaltung",
            "brief": "Ich möchte 25 m² Innenwand einmal weiß streichen. Hilf mir mit Farbe und Zubehör.",
        },
        {
            "name": "Wandregal montieren",
            "category": "Holz & Montage",
            "brief": "Ich möchte ein 80 cm breites Wandregal an einer Vollziegelwand montieren.",
        },
        {
            "name": "Kräuter pflanzen",
            "category": "Pflanzen & Balkon",
            "brief": "Ich möchte Küchenkräuter auf meinem Balkon ziehen und brauche einen Kasten mit Zubehör.",
        },
    ),
)
