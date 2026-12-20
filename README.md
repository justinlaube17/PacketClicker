# Packet Clicker

Baue aus einem einzelnen Hub ein weltweites Netzwerk auf. Sende Pakete, liefere sie auf 14 Routen aus und schalte 15 Gerätetypen frei. Die erste Firewall öffnet die Forschung und den RFC-Shop.

## Die ersten zwei Minuten

Starte das fertige Windows-Spiel mit **PacketClicker.exe**. Es benötigt keine separate Python-Installation.

1. Wähle **Spiel starten** und bestätige die Einführung.
2. Klicke zwölfmal auf den Würfel oder drücke zwölfmal die Leertaste.
3. Hol mit **E** die Prämie der Route Frankfurt → Ashburn ab. Die 38 zusätzlichen Pakete reichen zusammen mit deinen zwölf für den Hub.
4. Wähle **Freischalten** beim Hub und verbinde die Stecker mit den passenden Buchsen. Nach Bestehen kaufst du den Hub für 50 Pakete. Er liefert von allein 0,5 Pakete pro Sekunde.
5. Baue weitere Hubs oder spare auf den Switch. Jeder fünfte Auftrag bringt die doppelte Prämie. Du kannst dein Guthaben ausgeben, ohne den Fortschritt im Auftrag zu verlieren.

## Steuerung

| Aktion | Eingabe |
| --- | --- |
| Pakete senden | Würfel anklicken oder Leertaste |
| Auftrag abholen | Prämie anklicken oder E |
| Gerät auswählen und kaufen | ↑ ↓ und Enter, auch mit Mausrad und Klick |
| Kaufmenge wählen | ← → für 1, 10, 100 oder Max. |
| Ansichten wechseln | Tab und Umschalt + Tab |
| Shop durchblättern | Bild ↑, Bild ↓, Pos1, Ende |
| TCP-Handshake | Fliegendes Paket anklicken oder in der grünen Zone F drücken |
| Rote Störpakete abfangen | Anklicken oder die angezeigte Ziffer drücken |
| Netzwerkentscheidung treffen | Option anklicken oder 1 bzw. 2 drücken |
| Datenverkehr und Protokoll wechseln | L |
| Prestige | P, dann Strg + Enter oder den Aufstieg anklicken |
| Spielhilfe und Menü | F1 und Esc |

Bei drei perfekten Treffern im TCP-Handshake zählt jeder Klick fünf Sekunden lang doppelt. Ein abgefangenes Störpaket verkürzt den Angriff um 1,5 Sekunden. Während einer offenen Netzwerkentscheidung arbeitet die Hardware weiter.

### Training

Im Hauptmenü kannst du unter **Minispiel-Training** mit 1–6 jedes Spiel direkt üben. Enter startet eine Runde und wiederholt sie nach dem Ergebnis. Esc bringt dich zur Auswahl zurück. Deine Bestzeiten werden separat gespeichert.

| Gerät | Aufgabe |
| --- | --- |
| Hub | Stecker ziehen oder mit 1–3 wählen und mit A–C verbinden |
| Switch | Spur über 1–3 oder ← → wählen und mit ↓ oder Leertaste senden |
| Router | Die passende Route mit 1–3 wählen |
| Firewall | Erste passende Regel auswerten. A lässt durch, D verwirft |
| DNS-Server | Die Adresse zur Anfrage mit 1–4 wählen |
| Load Balancer | Mit 1–3 einen Server mit genug freier Kapazität wählen |

Im Hauptspiel kostet eine verlorene oder nach dem Start abgebrochene Freischaltung 25 % des Guthabens. Nach 15 Sekunden ist der nächste Versuch möglich. Die Anleitung und das Training kannst du jederzeit verlustfrei verlassen. Bei Fokusverlust pausieren laufende Prüfungen.

### Prestige und Pausen

Für die ersten fünf Aufstiege brauchst du jeweils eine Milliarde Pakete in einem Durchlauf. Jeder Aufstieg verdoppelt den dauerhaften Faktor. Mit Hyperscale verdreifacht er sich. Ab Prestige 5 steigt das nächste Ziel, sobald der Faktor über 32 liegt. Bei einem Faktor von 64 sind zum Beispiel zwei Milliarden Pakete nötig.

Hardware, Paketguthaben und der Fortschritt der laufenden Lieferung starten neu. Du behältst den Routenzähler, bestandene Prüfungen, Forschungen, RFC-Punkte, RFC-Upgrades, Erfolge und Trainingszeiten.

Im Menü pausiert die Runde. Wenn du das aktive Spielfenster in den Hintergrund legst, produziert die Hardware weiter. Nach mindestens einer Minute Abwesenheit bei geschlossenem Spiel werden beim Laden bis zu acht Stunden Produktion angerechnet. Dauerhafte Boni und automatische Klicks zählen mit.

## Spielstände

- Das fertige Spiel speichert unter `~/Documents/PacketClicker/packet_save.json`. Unter Windows entspricht das normalerweise `%USERPROFILE%\Documents\PacketClicker\packet_save.json`.
- Beim Start aus dem Quellcode liegt `packet_save.json` neben `packet_clicker.py`. Beide Varianten haben damit getrennte Spielstände.
- Das Spiel speichert im Hintergrund nach 30 Sekunden aktiver Zeit und bei wichtigen Aktionen. Beim Beenden wartet es auf den letzten Schreibvorgang.
- Die letzte lesbare Fassung liegt in `packet_save.json.bak`. Beim ersten Speichern eines älteren Formats bleibt das Original zusätzlich als `.v0.bak` oder `.v1.bak` erhalten. Beschädigte Dateien werden vor dem Ersetzen unter einem Namen mit `.corrupt-` gesichert.
- Bei einer neueren Dateiversion oder einem extern geänderten Spielstand erscheint eine Warnung. Schließe bei mehreren offenen Instanzen zuerst das Fenster mit der Warnung. Starte das Spiel anschließend neu, um den gespeicherten Stand zu laden.

## Entwicklung

Für den Quellstart genügt Pygame. Die folgenden PowerShell-Befehle richten Python 3.12 mit den Testabhängigkeiten ein.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe packet_clicker.py
```

Die Tests laufen mit temporären Spielständen und SDL-Testtreibern. [Der Kampagnentest](tests/test_campaign.py) spielt per Tastatur bis zum letzten Gerät und lädt das Ergebnis neu. Er nutzt eine virtuelle Uhr und löst die Minispiele anhand der angezeigten Informationen.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe packet_clicker.py --smoke-test
```

Für ein eigenständiges Paket auf dem jeweiligen Zielsystem installiert man die Build-Abhängigkeiten. Das Skript startet die fertige Datei aus einem leeren Ordner und prüft Ressourcen, Audio, Spielstart und Speichern.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_game.py
```

Die Ausgabe liegt unter `dist/`. Der bestehende GitHub-Workflow veröffentlicht bei einem Push auf `main` oder beim manuellen Start nach erfolgreichen Builds das Release `latest`.

Unter **Einstellungen** lassen sich Musik, Effekte, Bewegung, Auflösung und Bildrate anpassen. Dort sind auch die Credits und die Schriftlizenzen erreichbar. Siehe [Quellen und Musik](assets/CREDITS.txt), [Illustrationen und Originalprompts](ARTWORK.md) und [Schriftlizenzen](FONT_LICENSE.txt).
