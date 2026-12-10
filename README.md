# Werkraum · Agentic Retail

Werkraum ist eine lokale, deutschsprachige Einkaufssimulation. Auf der Startseite wählst du einen Shop. **Hornbach** öffnet die bestehende Projektwerkstatt mit UNIT und Marktbestätigung. Der fiktive **Demo-Baumarkt** zeigt einen zweiten Ablauf mit eigenem Sortiment und direkter Beratung. Das Backend prüft Artikelnummern und Stückzahlen, rechnet Bedarfsangaben in Packungen um und weist auf Budgetüberschreitungen hin. Die Bestellung wird erst durch einen Klick im Warenkorb simuliert.

## Technik und Architektur

Der Browser lädt HTML, CSS und JavaScript direkt vom Python-HTTP-Server. Er verwendet die JSON-API des gewählten Shops für Chat, Sortiment, Warenkorb und Bestellungen. Jeder Shop definiert seine eigenen Daten und seinen Planungsablauf. Die Shops teilen sich Modelltransport, Mengenvalidierung, Checkout und Oberfläche. Das Backend speichert Sitzungsdaten getrennt nach Shop in SQLite und spricht Gemma 4 über die OpenAI-kompatible API von Docker Model Runner an. Python verwendet die Standardbibliothek. JavaScript läuft direkt im Browser.

| Pfad | Verantwortung |
| --- | --- |
| `server.py` | Konfigurierbarer HTTP-Start, statische Dateien, HTTP-Routen, Eingabeprüfung und Sitzungs-Cookie |
| `catalog.py` | Bestehendes Hornbach-Sortiment und Reichweiten je Verkaufseinheit |
| `werkraum/config.py` | Standardwerte und Einstellungen aus der Prozessumgebung |
| `werkraum/shops/` | Registrierung und getrennte Planungsabläufe für Hornbach und den Demo-Baumarkt |
| `werkraum/shop.py` | Format für Shop-Konfiguration, Sortiment und Projektideen |
| `werkraum/planning.py` | Gesprächskontext, Wiederholungsversuch und Prüfung von Modellplänen für den gewählten Shop |
| `werkraum/model.py` | Aufrufe und Erreichbarkeitsprüfung des Modell-Endpunkts |
| `werkraum/retail.py` | Warenkorbregeln, Projekt-Reset und simulierte Bestellungen |
| `werkraum/sessions.py` | Lesen und Speichern von Sitzungen in SQLite mit Sperren für parallele Änderungen |
| `templates/`, `werkraum/views.py` | Shop-Auswahl und gemeinsame HTML-Ansicht mit Shop-Konfiguration |
| `public/` | Stile, Interaktionen im Browser und statische Bilder |
| `tests/` | Automatisierte Tests, einschließlich HTTP-Abläufen mit einem lokalen Modell-Stub |

### HTTP-Schnittstelle

Die Startseite liegt unter `/`. Die Projektwerkstätten liegen unter `/shops/hornbach/` und `/shops/demo/`. Für die folgende API setzt der Browser den jeweiligen Shop-Pfad voran, zum Beispiel `GET /shops/demo/api/state`. Bestehende Aufrufe an `/api/…` verwenden den Hornbach-Shop. `/index.html` führt direkt dorthin.

| Methode und Pfad | Verhalten |
| --- | --- |
| `GET /api/health` | Meldet, ob das konfigurierte Modell in der Modellliste verfügbar ist |
| `GET /api/state` | Liefert Chat, Warenkorb, Bestellungen, Katalog und Modellname zur aktuellen Sitzung |
| `POST /api/chat` | Nimmt `{"message":"…"}` an. Die Antwort aktualisiert den Dialog und enthält gegebenenfalls einen neuen Warenkorb |
| `POST /api/cart/add` | Fügt einen Artikel aus dem aktiven Sortiment hinzu oder erhöht seine Menge. Beispiel für Hornbach `{"id":"B1","qty":1}` |
| `POST /api/checkout` | Schließt mit `{}` die simulierte Bestellung ab und leert Chat und Warenkorb |
| `POST /api/reset` | Leert mit `{}` Chat und Warenkorb. Die Bestellhistorie bleibt erhalten |

POST-Aufrufe verwenden `Content-Type: application/json`. Erfolgreiche Aufrufe der Sitzungsrouten liefern den aktualisierten Zustand. Der Browser ordnet ihn über das Cookie `werkraum` zu. Chat, Warenkorb und Bestellungen werden pro Shop gespeichert. Bestehende Werkraum-Sitzungen erscheinen automatisch bei Hornbach.

### Einen Shop ergänzen

1. Lege unter `werkraum/shops/` ein Modul mit einer `Shop`-Konfiguration an. Vergib einen stabilen URL-Namen und definiere Sortiment, Preise in Eurocent, Reichweiten und optionale Projektideen.
2. Gib der Konfiguration eine eigene Planungsfunktion. Sie kann `request_plan` aus `werkraum/planning.py` mit einem Shop-Prompt aufrufen und eigene Geschäftsregeln ergänzen. Der Demo-Baumarkt zeigt den direkten Einstieg, Hornbach die zusätzliche Marktbestätigung.
3. Registriere den Shop in `werkraum/shops/__init__.py`. Der Link erscheint in der Shop-Auswahl. Prüfe Katalog, Modellplan, Warenkorb und getrennte Sitzung.

## Lokal starten

Du brauchst Git, Python **3.13** für die empfohlene Entwicklungsumgebung und einen aktuellen Browser. Für Antworten von UNIT brauchst du Docker Model Runner mit Gemma 4. Sortiment, manueller Warenkorb und simulierter Checkout funktionieren auch bei ausgeschaltetem Modell.

### 1. Repository und Python-Umgebung einrichten

```sh
git clone https://github.com/nicolasb49/UNIT-agentic-retail.git
cd UNIT-agentic-retail
python3.13 -m venv .venv
. .venv/bin/activate
```

Für den Start sind keine Python-Pakete zu installieren. Wer Entwicklungsprüfungen ausführt, installiert Ruff wie unter [Testen und Entwickeln](#testen-und-entwickeln) beschrieben.

### 2. Docker Model Runner einrichten

Starte Docker Desktop. Aktiviere den Model Runner mit TCP-Zugriff und lade das Standardmodell.

```sh
docker desktop enable model-runner --tcp=12434
docker model pull ai/gemma4
```

Der Modell-Endpunkt ist auch mit Docker Engine verfügbar. Für die Einrichtung auf anderen Plattformen siehe [Docker Model Runner](https://docs.docker.com/ai/model-runner/get-started/).

### 3. Anwendung starten

```sh
python server.py
```

Öffne die [Shop-Auswahl](http://127.0.0.1:8765) und klicke auf Hornbach oder den Demo-Baumarkt. Über **Shop wechseln** kommst du zurück. Der Server bindet an `127.0.0.1`. Mit `Ctrl+C` beendest du ihn. Wenn der Port belegt ist, starte zum Beispiel mit `PORT=9000 python server.py` und öffne Port `9000` im Browser.

### Anwendung mit Docker Compose starten

Nach der Einrichtung von Docker Model Runner kannst du die Anwendung statt mit lokalem Python auch in einem Container starten. Dafür sind keine lokale virtuelle Umgebung und keine Python-Installation nötig.

```sh
docker compose up --build
```

Öffne anschließend die [Shop-Auswahl](http://127.0.0.1:8765). Der Container erreicht den Model Runner auf dem Host über `host.docker.internal`; die Compose-Datei enthält dafür auch die Zuordnung für Linux. Wenn dein Modell-Endpunkt abweicht, kannst du `DOCKER_MODEL_BASE_URL` in `.env` setzen. Für einen anderen lokalen HTTP-Port kannst du dort beispielsweise `HOST_PORT=9000` eintragen und anschließend Port `9000` im Browser öffnen.

Die Sitzungsdatenbank liegt im benannten Docker-Volume `werkraum-data` und bleibt beim Neubau oder Neustart erhalten. Beende die Container mit `Ctrl+C` oder `docker compose down`. `docker compose down -v` löscht zusätzlich das Volume und damit alle simulierten Sitzungen und Bestellungen.

Nach Codeänderungen baust du das Image mit `docker compose up --build` neu. Für VS Code kannst du denselben Befehl direkt im integrierten Terminal ausführen; mit der Erweiterung **Docker** lassen sich Container, Images, Logs und das Volume zusätzlich über die Seitenleiste verwalten.

### Optionale Konfiguration

Die Anwendung liest die Prozessumgebung. Für dauerhaft abweichende lokale Werte kannst du [.env.example](.env.example) kopieren, die Kopie ändern und sie vor dem Start in einer POSIX-Shell exportieren.

```sh
cp -n .env.example .env
# Bei Bedarf .env bearbeiten, dann die Werte für den Prozess exportieren.
set -a
. ./.env
set +a
python server.py
```

| Variable | Standard | Bedeutung |
| --- | --- | --- |
| `HOST` | `127.0.0.1` | Adresse, an die der HTTP-Server bindet. Im Container wird `0.0.0.0` verwendet |
| `PORT` | `8765` | HTTP-Port. `0` überlässt die Auswahl eines freien Ports dem Betriebssystem |
| `MODEL` | `ai/gemma4` | Name des im Runner verfügbaren Modells |
| `MODEL_BASE_URL` | `http://127.0.0.1:12434/engines/v1` | Basis-URL für `/models` und `/chat/completions` |
| `WERKRAUM_DB` | `.werkraum.sqlite3` im Repository | Pfad zur Sitzungsdatenbank. Ein angegebener relativer Pfad bezieht sich auf das Arbeitsverzeichnis. Der übergeordnete Ordner muss existieren |

Bei einem Offline-Hinweis prüfe `docker model list` und `curl -fsS http://127.0.0.1:12434/engines/v1/models`. Die Modellliste sollte das konfigurierte Modell enthalten. `/api/health` zeigt, welche Modellkonfiguration Werkraum verwendet.

### Ein Projekt ausprobieren

Wähle Hornbach und schreibe UNIT beispielsweise „Ich möchte auf meinem Balkon 2,25 m² mit Holzfliesen belegen. Hilf mir bei der Planung.“ Bestätige auf Nachfrage den Einkauf bei Hornbach und ergänze bei Bedarf dein Budget oder Angaben zum Untergrund. Im Demo-Baumarkt kannst du zum Beispiel direkt mit „Ich möchte 25 m² Innenwand einmal weiß streichen“ starten. Öffne anschließend „Warenkorb prüfen“ oder suche im Sortiment nach einer Artikelnummer. Mit „Selbst bestellen · Simulation“ erstellst du einen Beleg, den du unter „Bestellungen“ findest. „Neues Projekt“ leert Chat und Warenkorb des ausgewählten Shops und behält dessen bisherige Bestellungen.

Änderungen in `catalog.py` stehen nach einem Serverneustart sowohl im Sortiment als auch für UNIT bereit. Behalte bestehende Artikelnummern bei, da SQLite sie im Warenkorb referenziert.

## Testen und Entwickeln

Verwende die aktivierte virtuelle Umgebung und Node.js **22** für die JavaScript-Syntaxprüfung. Die lokalen Prüfungen und die CI nutzen dieselben Befehle.

```sh
python -m pip install -r requirements-dev.txt
python -m ruff format --check
python -m ruff check
node --check public/app.js
python -m compileall -q server.py catalog.py werkraum tests
python -m unittest discover -s tests -v
git diff --check
```

Die Tests verwenden temporäre SQLite-Dateien und einen Modell-Stub auf Loopback. Docker und ein Modelldownload sind dafür entbehrlich. CI prüft die empfohlene Python-Version 3.13 und zusätzlich die bestehende Kompatibilität mit Python 3.9. Browserdateien werden direkt ausgeliefert und Python wird als Skript gestartet. Der Kompilierungsschritt prüft den Python-Code vor den Tests.

## Zusammenarbeit

`main` ist geschützt. Beginne von `main` aus auf einem `feature/`-, `fix/`-, `refactor/`- oder `docs/`-Branch. Stelle die Änderung per Pull Request gegen `main` vor. Nicolas (`@nicolasb49`) übernimmt als globaler Code Owner den finalen Review und den manuellen Merge nach erfolgreichen Prüfungen.

[CONTRIBUTING.md](CONTRIBUTING.md) beschreibt Branches, Commits, Issues, Qualitätsstandards und die manuelle GitHub-Konfiguration. [AGENTS.md](AGENTS.md) enthält Arbeitsregeln für Coding-Assistenten.
