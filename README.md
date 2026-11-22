# Werkraum

Lokale deutschsprachige Baumarkt-Simulation. Gemma 4 plant Projekte im Dialog und entscheidet anhand des Gesprächs, ob eine Rückfrage oder eine Warenkorbänderung passt. Das Backend prüft die Artikelnummern und Mengen, berechnet die Preise und speichert den Einkauf. Das Sortiment und sämtliche Bestellungen sind fiktiv.

## Start auf dem Mac

### Voraussetzungen

- Docker Desktop
- Python ab 3.9
- macOS im Terminal

Docker Desktop starten und dann einmalig den lokalen Model Runner einrichten sowie das Modell laden:

```sh
docker desktop enable model-runner --tcp=12434
docker model pull ai/gemma4
```

Das Repository klonen und in das Projektverzeichnis wechseln:

```sh
git clone https://github.com/nicolasb49/agentic-retail.git
cd agentic-retail
```

Anschließend die virtuelle Python-Umgebung erstellen und die App starten:

```sh
python3 -m venv .venv
.venv/bin/python server.py
```

[Projektwerkstatt öffnen](http://127.0.0.1:8765). Zusätzliche Python- oder JavaScript-Pakete sind entbehrlich. Die App stoppen mit `Strg+C`.

Der Port `8765` muss frei sein. Wenn der laufende Server unter einem anderen Port starten soll:

```sh
PORT=9000 .venv/bin/python server.py
```

Danach die Adresse `http://127.0.0.1:9000` öffnen.

## Sortiment und Suche

Der Shop und Gemma verwenden denselben Katalog in `catalog.py`. Jeder Artikel hat eine stabile Artikelnummer, einen Preis und eine Liefereinheit mit Maßen, Set-Inhalt oder Reichweite. Ergänzungen im Katalog werden nach einem Serverneustart im Shop und im Chat verfügbar. Im Shop kannst du nach Material oder Artikelnummer suchen, eine Abteilung öffnen und Artikel direkt in den Warenkorb legen oder im Projekt besprechen.

## Ausprobieren

„Ich möchte eine Sauna für mein Badezimmer. Kaufe mir alles dafür ein. Frag nach, wenn dir Angaben fehlen.“

Ein freies Projekt über mehrere Abteilungen: „Ich möchte im Flur ein 80 cm breites Wandregal mit Akku-Licht montieren. Die Wand ist aus Vollziegel, Säge und Bohrmaschine habe ich. Stell mir das Material für unter 100 Euro zusammen.“

Gemma kann beispielsweise Akustikpaneele für das Homeoffice, eine Anzuchtstation oder eine Fahrradwerkstatt zusammenstellen. Der Chat zeigt die Begründung der Auswahl und bei flächen- oder mengenbasierten Artikeln die Packungsrechnung. Über „Warenkorb prüfen“ springst du zum aktuellen Vorschlag. Änderungen sind im Chat möglich. Erst ein Klick auf „Selbst bestellen · Simulation“ löst die simulierte Bestellung aus.

Chat, Warenkorb und Bestellungen werden in `.werkraum.sqlite3` gespeichert. Ein lokales Browser-Cookie ordnet sie der Sitzung zu. „Neues Projekt“ leert Chat und Warenkorb. Die bisherigen Bestellungen bleiben erhalten.

Optional lassen sich `PORT`, `MODEL`, `MODEL_BASE_URL` und `WERKRAUM_DB` beim Start setzen. Standardmäßig bindet die App an die Loopback-Adresse und spricht Docker unter `http://127.0.0.1:12434/engines/v1` an.
