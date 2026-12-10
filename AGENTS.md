# Arbeit mit Coding-Assistenten

## Einstieg

- Lies [README.md](README.md) für Setup und Schnittstellen und [CONTRIBUTING.md](CONTRIBUTING.md) für den Entwicklungs- und Reviewprozess.
- Prüfe Arbeitsbranch und lokale Änderungen vor dem Bearbeiten. Nutze einen separaten Branch mit `feature/`, `fix/`, `refactor/` oder `docs/`. Respektiere bestehende lokale Arbeit.
- Nicolas (`@nicolasb49`) verantwortet den finalen Review und den manuellen Merge. `main` ist geschützt. GitHub-Berechtigungen und Rulesets brauchen eine explizite Freigabe.

## Modulgrenzen

- `server.py` bindet die HTTP-API an `werkraum/` an. Neue Fachlogik gehört zu Planung, Warenkorb oder Speicherung. Modell-HTTP-Aufrufe gehören nach `werkraum/model.py`.
- Unternehmensspezifische Sortimente und Planungsregeln gehören in die Konfiguration unter `werkraum/shops/`. `catalog.py` enthält das bestehende Hornbach-Sortiment. Verwende stabile Artikelnummern, Preise in Eurocent und eine eindeutige Liefereinheit.
- `public/` bleibt direkt im Browser lauffähig. Die gemeinsame Oberfläche erhält Shop-Daten aus `templates/` und verwendet die API des aktuellen Shops. Stimme Änderungen am JSON-Vertrag mit der Oberfläche und den Tests ab.
- Prüfe bei Änderungen an der Speicherung, ob vorhandene Hornbach-Sitzungen weiter verfügbar sind und Warenkörbe, Chats und Bestellungen zwischen Shops getrennt bleiben. Verwende bei Tests eine temporäre Datenbank und synthetische Dialoge.
- Halte die Grenze zwischen Modellplanung und Checkout ein. UNIT darf nach erfolgreicher Prüfung den Warenkorb vorschlagen oder ersetzen. Die Bestellung entsteht durch den expliziten Checkout.

## Prüfung und Übergabe

- Führe für den betroffenen Code die Prüfungen aus der README aus. Die HTTP-Tests laufen mit einem Modell-Stub. Bei Prompt-, Modell- oder Browseränderungen prüfe den betroffenen Ablauf zusätzlich mit der Anwendung, sofern die Umgebung verfügbar ist.
- Halte Diffs auftragsbezogen. Aktualisiere die Dokumentation bei Änderungen an Konfiguration, Startbefehlen, Schnittstellen oder Verhalten.
- Halte Zugangsdaten, lokale `.env`-Dateien, SQLite-Daten und virtuelle Umgebungen aus dem Diff. Nutze [.env.example](.env.example) für neue Konfigurationsbeispiele.
- Nenne bei der Übergabe die betroffenen Komponenten, die Ergebnisse der Prüfungen und erforderliche manuelle Schritte.
