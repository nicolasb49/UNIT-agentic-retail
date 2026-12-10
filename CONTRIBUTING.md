# Zu Werkraum beitragen

## Issues und Arbeitsumfang

Melde reproduzierbare Fehler über die Vorlage **Fehler melden**. Füge erwartetes und beobachtetes Verhalten, Schritte zur Reproduktion und die betroffenen Versionen hinzu. Beschreibe bei neuen Funktionen über **Feature vorschlagen** zunächst den Anwendungsfall und das prüfbare Ergebnis. Wenn mehrere Komponenten betroffen sind oder sich ein Datenformat ändert, stimme den Umfang vor der Implementierung im Issue ab.

Entferne Zugangsdaten, Sitzungs-Cookies, private Dialoge und lokale Datenbankinhalte aus Logs, Screenshots und Beispielen.

## Branches und Commits

Hole zunächst den aktuellen Stand von `main` und lege einen Arbeitsbranch an.

```sh
git fetch origin
git switch -c feature/abteilungssuche origin/main
```

| Präfix | Zweck | Beispiel |
| --- | --- | --- |
| `feature/` | Neues Verhalten | `feature/abteilungssuche` |
| `fix/` | Fehlerbehebung | `fix/warenkorb-menge` |
| `refactor/` | Interne Änderung der Struktur | `refactor/modell-adapter` |
| `docs/` | Dokumentationsänderung | `docs/lokaler-start` |

Verwende Kleinbuchstaben und Bindestriche im Branch-Namen. Commits sollten klar abgegrenzt sein. Schreibe einen kurzen Betreff im Format `<typ>: <änderung>`. Verwende `feat`, `fix`, `refactor`, `docs`, `test`, `ci` oder `chore`. Beispiel `fix: Begrenze die Stückzahl pro Artikel`.

## Pull Requests und Review

1. Öffne einen Pull Request gegen `main`. Nutze einen Entwurf, solange Fehlersuche oder Implementierung laufen.
2. Fülle die PR-Vorlage aus. Verknüpfe vorhandene Issues, beschreibe Auswirkungen auf Schnittstellen und Daten und nenne lokale Testbefehle mit Ergebnissen. Bei UI-Änderungen helfen konkrete Prüfschritte und bei Bedarf Screenshots.
3. Schalte den PR auf **Ready for review**, sobald die Änderung geprüft ist. Nicolas prüft insbesondere Verhalten, Schnittstellen, Bestandsdaten und Abdeckung. Fachliche Mitreviews sind willkommen.
4. Bearbeite Rückmeldungen im selben PR. Nach erfolgreicher CI und abgeschlossenem Review führt Nicolas den Merge manuell durch.

Verantwortlichkeiten stehen in [.github/CODEOWNERS](.github/CODEOWNERS). Spezifische Pfade können unter der globalen Regel ergänzt werden. Halte Nicolas bei solchen Regeln als Owner eingetragen, solange er den finalen Review verantwortet. Im Ruleset ist zu berücksichtigen, dass bei einer Pfadregel mit mehreren Owners die Freigabe eines Owners für GitHub genügt.

## Entwicklungsstandards

- **Schnittstellen.** HTTP, Modelltransport, Planung, Warenkorb und Speicherung gehören in ihre jeweiligen Module. Bewahre die Felder der JSON-Schnittstelle, bestehende Artikelnummern und das Sitzungsformat oder dokumentiere und teste eine nötige Migration.
- **Formatierung.** Verwende `snake_case` für Python und `camelCase` für JavaScript-Funktionen und Variablen. Python nutzt vier Leerzeichen und Ruff. Frontend und YAML nutzen für neue Abschnitte zwei Leerzeichen gemäß [.editorconfig](.editorconfig). Orientiere dich bei bestehenden Blöcken an ihrer Umgebung. Sprache in der Oberfläche und Dokumentation ist Deutsch.
- **Fehlerbehandlung.** Prüfe externe Eingaben an den Modulgrenzen. API-Fehler, die die Anwendung behandelt, verwenden ein JSON-Feld `error` und einen passenden HTTP-Status. Ungültige Eingaben ergeben `400`, unbrauchbare Modellantworten `502`, fehlende Modellverbindung `503` und Speicherfehler `500`. Antworten und Logs sollen die Ursache einordnen, ohne rohe Modellantworten, Zugangsdaten oder Sitzungsinhalte offenzulegen.
- **Tests.** Decke bei geändertem Verhalten den typischen Ablauf und den relevanten Fehlerfall ab. Verwende Modell-Stubs und temporäre Datenbanken. Prüfe bei Änderungen an Prompt oder Modell-Adapter zusätzlich den Dialog mit dem lokal konfigurierten Modell. Prüfe sichtbare Abläufe im Browser.
- **Abhängigkeiten.** Bevorzuge Standardbibliothek und Browser-APIs. Pflege Entwicklerpakete mit exakter Version in `requirements-dev.txt` und GitHub-Actions-Referenzen mit Commit-SHA und Versionskommentar. Begründe neue Pakete im PR und aktualisiere das Setup.
- **Lokale Daten.** Belasse Einstellungen in `.env`, Datenbanken und virtuelle Umgebungen lokal. Nutze `git status --short` und `git diff --cached` vor dem Commit. CI meldet versionierte Dateien, die unter die Ignore-Regeln fallen.

Die Befehle stehen in [README.md](README.md#testen-und-entwickeln). Der Statuscheck **Quality checks** bündelt Ruff, JavaScript-Syntax, die Prüfung auf versionierte lokale Dateien, Python-Kompilierung und Regressionstests. Bei reinen Dokumentationsänderungen läuft derselbe Check.

## GitHub-Einstellungen für Nicolas

Die folgenden Einstellungen werden in GitHub manuell überprüft und bei Bedarf freigegeben. Der Workflow definiert den Check, das Repository-Ruleset legt dessen Verbindlichkeit fest.

1. **Ruleset für `main`.** Das vorhandene aktive Ruleset auf `main` prüfen. Pull Requests, mindestens eine Freigabe, Code-Owner-Review und aufgelöste Review-Kommentare verlangen. Veraltete Freigaben nach neuen Änderungen verwerfen. Direkt-, Force-Pushes und Löschen gemäß bestehendem Schutz unterbinden.
2. **CI als Pflichtcheck.** Actions und die drei im [Workflow](.github/workflows/quality.yml) referenzierten offiziellen Actions erlauben. Sobald GitHub einen Lauf registriert hat, den Check **Quality checks** im Ruleset als Pflichtcheck mit GitHub Actions als Quelle auswählen. Beim Einführen von CODEOWNERS den Review von Nicolas im ersten PR manuell anfragen, da GitHub die Datei des Zielbranches verwendet.
3. **Merge-Berechtigung.** Prüfen, ob die Einstellungen und Bypass-Rollen den Merge in `main` tatsächlich auf Nicolas begrenzen. CODEOWNERS regelt Review-Anfragen und Freigaben. Wenn für die Durchsetzung ein Ruleset mit **Restrict updates** nötig ist, den dafür nötigen Bypass auf den berechtigten Owner und **For pull requests only** begrenzen. Eine solche Einschränkung getrennt von den Prüfregeln halten, damit die Merge-Berechtigung keinen Bypass für Review oder CI gewährt. GitHub erlaubt Nicolas als Autor keine Selbstfreigabe. Vor eigenen PRs den Review und eine gegebenenfalls nötige Ausnahme von der alleinigen Code-Owner-Regel vereinbaren.
4. **Repository-Optionen.** **Allow auto-merge** deaktiviert lassen, Issues für die Vorlagen aktivieren und `@nicolasb49` den nötigen Schreibzugriff für CODEOWNERS bestätigen. Secret Scanning und Push Protection aktivieren, sofern der Repository-Tarif es unterstützt.

[GitHub-Rulesets und verfügbare Regeln](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets) · [Code Owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) · [GitHub-Sicherheitsfunktionen](https://docs.github.com/en/code-security/getting-started/github-security-features)
