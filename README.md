# Cantina – Schul- und Kantinenessen (OPC)

Home-Assistant-Integration für das Bestellportal **OPC WebApp**. Über dieses
Portal bestellen Eltern und Schüler in vielen deutschen Kommunen, Schulen und
bei Caterern das Mittagessen, ebenso Beschäftigte in manchen Betriebskantinen.
Die Integration zeigt in Home Assistant an:

- welche Gerichte es an den kommenden Tagen gibt (aktuelle und nächste Woche),
- was für heute und die nächsten Tage bestellt ist,
- ob für den nächsten Schultag noch eine Bestellung fehlt.

Damit lässt sich der Speiseplan aufs Dashboard holen, und eine Automation kann
rechtzeitig vor der Bestellfrist erinnern, wenn jemand das Bestellen vergessen
hat. Die Integration **liest nur**, sie bestellt oder storniert nichts. Sie
meldet sich mit denselben Zugangsdaten an wie die Bestellseite (Kartennummer
und Passwort) und fragt den Menüplan standardmäßig alle 4 Stunden ab.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/dashboard-dark.png">
  <img alt="Dashboard mit Warnung 'Für den nächsten Schultag ist nichts bestellt!', dem heutigen Gericht, den verfügbaren Gerichten und einer Wochenübersicht" src="docs/dashboard-light.png">
</picture>

<sub>Dashboard aus den mitgelieferten [Beispielkarten](#beispiele-karten-und-automationen) (Demo-Daten).</sub>

<img alt="Push-Benachrichtigungen: 'Für Dienstag (01.12.2026) wurde noch nichts bestellt!' und eine Wochenübersicht" src="docs/notification.png" width="420">

<sub>Erinnerung per [Blueprint](#erinnerung-als-blueprint) und Wochenübersicht per
[Beispiel-Automation](examples/automations/wochenplan_sonntag.yaml) in der Home-Assistant-App (Darstellung beispielhaft).</sub>

Entwickelt und getestet mit `schulessen-bestellung.lspb.de` der Stadt
Paderborn. Viele weitere Instanzen der OPC WebApp sollten ebenfalls
funktionieren, sind aber noch ungetestet. Die Basis-URL ist konfigurierbar,
siehe [Kompatible Instanzen](#kompatible-instanzen). Rückmeldungen zu
anderen Instanzen, ob es klappt oder nicht, bitte als
[Issue](https://github.com/redeye86/ha-cantina/issues/new).

> Früher hieß die Integration `schulessen_lspb` (Repo `ha-schulessen-lspb`).
> Wer von dort kommt: siehe [Umstieg von `schulessen_lspb`](#umstieg-von-schulessen_lspb).

## Funktionsumfang

Bestellungen sind meist nur bis zu einer Frist vor dem Essenstag möglich (in
Paderborn bis 15:00 Uhr am Vortag). Deshalb zielen die Warn-Entities nicht
auf "heute" (das ist längst fixiert), sondern auf den **nächsten Schultag**,
also den Tag, für den man jetzt noch etwas ändern kann.

- **`sensor.schulessen_bestellt_heute`** (Anzeigename "Schulessen aktuelles
  Essen") – zeigt bis 14:00 Uhr das heutige bestellte Gericht, danach
  automatisch das des nächsten Schultags (Umschalt-Stunde einstellbar über
  die Integrations-Optionen). Zustand ist nur der Gerichtname; `date`,
  `weekday` und `is_today` liegen als Attribute daneben, damit man sie in
  einer Karte frei formatieren kann (fertige Karte:
  [`aktuelles_essen.yaml`](examples/cards/aktuelles_essen.yaml)).
- **`sensor.schulessen_naechster_schultag`** – bestelltes Gericht (oder
  "Nichts bestellt") für den nächsten Tag mit Angeboten.
- **`sensor.schulessen_menueplan`** – Liste aller kommenden Tage (aktuelle +
  nächste Woche) mit allen verfügbaren Gerichten je Tag und ob/welches
  bestellt wurde (Attribut `days`).
- **`sensor.schulessen_bestellungen_im_voraus`** – Anzahl der Tage ab heute,
  für die bereits eine Bestellung vorliegt.
- **`binary_sensor.schulessen_nicht_bestellt`** – **on**, wenn es für den
  nächsten Schultag Angebote gibt, aber nichts bestellt wurde. Damit lässt
  sich eine Erinnerungs-Automation bauen.

Die Integration bestellt nichts – sie liest nur.

## Action: `cantina.refresh`

Ruft den Menüplan sofort neu ab, statt auf das reguläre Abfrageintervall zu
warten (Standard: alle 4 Stunden, einstellbar über die Integrations-Optionen,
mindestens 30 Minuten). Statt das Intervall klein zu machen, lieber gezielt
kurz vor der 15-Uhr-Bestellgrenze einen frischen Abruf per Automation auslösen.

## Installation über HACS

1. In HACS nach "Cantina" suchen und "Cantina – Schul- und Kantinenessen
   (OPC)" installieren, dann Home Assistant neu starten.
   (Alternativ, z.B. für Vorabversionen: dieses Repository als "Custom
   Repository", Kategorie Integration, hinzufügen.)
2. Einstellungen → Geräte & Dienste → Integration hinzufügen → "Cantina"
   suchen.
3. Kartennummer und Passwort eingeben (dieselben Zugangsdaten wie auf der
   Bestellseite) und die Basis-URL der eigenen Instanz (Standard ist
   Paderborn).

Ändert sich das Passwort im Bestellportal, hört die Integration auf
abzufragen und Home Assistant meldet unter Einstellungen "Erneute Anmeldung
erforderlich". Dort das neue Passwort eingeben, eine Neueinrichtung ist nicht
nötig.

Die Entities heißen unabhängig vom Integrationsnamen
`sensor.schulessen_*` bzw. `binary_sensor.schulessen_nicht_bestellt`. Wer
mehrere Konten einrichtet, bekommt für das zweite Konto IDs mit `_2` am Ende.

## Kompatible Instanzen

OPC betreibt mehrere, äußerlich ähnliche Produkte. Unterstützt wird nur die
aktuelle **OPC WebApp** (Version 2.8.x). So erkennt man sie:

- die Login-Seite liegt unter `<basis-url>/login` und zeigt unten "OPC®
  WebApp",
- im Seitenquelltext steht `OPC.WebApp.LoginPage`.

**Nicht** unterstützt werden "Menüdispo" (Seitentitel "Menüdispo" oder
"Version 1.8.x" in der Fußzeile) und die alte "WebBestellung" unter
`www.opc-asp.de/<kunde>/` ohne `/login`. Viele alte
`www.opc-asp.de/<kunde>`-Adressen leiten inzwischen auf eine neue
`<kunde>.ddns.opc-asp.de`-Instanz um. Dann diese neue Adresse als Basis-URL
eintragen.

> [!IMPORTANT]
> **Mit echtem Login getestet ist bisher nur Paderborn.** Alle anderen
> Instanzen in der Liste sind ungetestet: Sie laufen nachweislich mit der
> gleichen Software, und die Integration kommt bei ihnen bis zur Prüfung der
> Zugangsdaten. Ob danach Menüplan und Bestellstatus korrekt erscheinen,
> konnte mangels Zugangsdaten nicht geprüft werden.
>
> Die Liste ist außerdem **nicht vollständig**. Es gibt sehr wahrscheinlich
> viele weitere Instanzen, die nirgends öffentlich verlinkt sind. Auch eine
> Instanz, die hier fehlt, funktioniert vermutlich, wenn sie die oben
> genannten Merkmale hat.

**Bitte ein [Issue](https://github.com/redeye86/ha-cantina/issues/new)
erstellen**, wenn

- es bei einer Instanz Probleme gibt (Login schlägt fehl, Gerichte fehlen
  oder erscheinen falsch, Bestellungen werden nicht erkannt). Hilfreich sind
  die Basis-URL und das [Debug-Log](#tage-ohne-mensaverpflegung), bitte ohne
  Kartennummer und Passwort.
- die Integration bei einer Instanz funktioniert, die hier noch als
  ungetestet steht oder ganz fehlt. Dann wird sie in die Liste aufgenommen
  bzw. als getestet markiert.

Die Liste enthält Instanzen, die öffentlich auffindbar sind und technisch zur
WebApp passen (Stand November 2026).

Legende (alles ohne Login geprüft, außer Paderborn): ✅ öffentlicher
Speiseplan wird vom Parser gelesen · 🔒 Speiseplan nur nach Login sichtbar ·
○ öffentlich keine Angebote sichtbar

**Kommunen / Schulträger**

| Instanz | Basis-URL | |
|---|---|---|
| Stadt Paderborn | `https://schulessen-bestellung.lspb.de` | 🔒 mit Login getestet |
| Stadt Ibbenbüren | `https://ibbenbueren.ddns.opc-asp.de` | 🔒 |
| Stadt Heidelberg | `https://heidelberg.ddns.opc-asp.de` | ○ |
| Stadt Hückelhoven | `https://hueckelhoven.ddns.opc-asp.de` | 🔒 |
| Kreisverwaltung Germersheim (u.a. EG Wörth, IGS Wörth, Goethe-Gymnasium Germersheim) | `https://kv-germersheim.ddns.opc-asp.de` | 🔒 |
| Bad Driburg | `https://bad-driburg.ddns.opc-asp.de` | ○ |
| Spelle | `https://spelle.ddns.opc-asp.de` | ○ |
| KV Südwestpfalz | `https://kv-swp.ddns.opc-asp.de` | ○ |
| KVLH | `https://www.opc-asp.de/kvrpk` | ○ |

**Schulen**

| Instanz | Basis-URL | |
|---|---|---|
| Franz-Stock-Gymnasium Arnsberg | `https://fsg-arnsberg.ddns.opc-asp.de` | ✅ |
| EG Halle | `https://eg-halle.ddns.opc-asp.de` | ✅ |
| Staatl. Realschule Coburg II | `https://rs-coburg.ddns.opc-asp.de` | ✅ |
| Schulstiftung Seligenthal | `https://st.dns.opc-asp.de` | ✅ |
| Mensa KFG Bonn | `https://kfgbonn.ddns.opc-asp.de` | ✅ |
| Sekundarschule Borchen | `https://sebo.ddns.opc-asp.de` | ✅ |
| Mensa Altenerding | `https://mensa-altenerding.ddns.opc-asp.de` | ✅ |
| GeS Mittelkreis Goch | `https://ges-mittelkreis-goch.ddns.opc-asp.de` | ○ |

**Caterer** (beliefern mehrere Schulen)

| Instanz | Basis-URL | |
|---|---|---|
| FPS-Catering (u.a. Sophie-Opel-Schule, Neubergschule Neckarsulm) | `https://fps-catering.ddns.opc-asp.de` | ○ |
| Partyfeuerwehr (u.a. Lilienthal-Gymnasium) | `https://partyfeuerwehr.ddns.opc-asp.de` | 🔒 |
| Marcus Beran | `https://marcus-beran.ddns.opc-asp.de` | ○ |
| HesseWirtschaft GmbH | `https://hessewirtschaft.ddns.opc-asp.de` | 🔒 |

Bekannte **nicht kompatible** Instanzen: Menüdispo (u.a. Marsberg,
Esterwegen, ACG Bonn, OHS Herford, St. Hildegard Ulm, GS Reichshof, Mensa
Biberach) sowie die alte WebBestellung (u.a. JFD Rheine, IGS
Mainz-Hechtsheim, Ursulinenrealschule Köln).

## Erinnerung als Blueprint

[![Blueprint importieren](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fredeye86%2Fha-cantina%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fcantina%2Fnicht_bestellt.yaml)

Der Blueprint [`nicht_bestellt.yaml`](blueprints/automation/cantina/nicht_bestellt.yaml)
ruft zur gewählten Uhrzeit frische Daten ab und führt beliebige Aktionen aus
(z.B. eine Push-Nachricht), wenn für den nächsten Schultag noch nichts bestellt
ist. Einstellbar sind Uhrzeit, Wochentage und die Aktionen; in Texten stehen
`{{ weekday }}` und `{{ date }}` für den betroffenen Tag bereit, z.B. als
Nachricht `Für {{ weekday }} ({{ date }}) wurde noch nichts bestellt!`. Die Uhrzeit
sollte vor der Bestellfrist der eigenen Instanz liegen (Paderborn: 15:00 am
Vortag, andere Instanzen haben andere Fristen).

## Beispiele: Karten und Automationen

Fertige YAML-Dateien zum Kopieren liegen in [`examples/`](examples/). Karten
im Dashboard über "Karte hinzufügen → Manuell" einfügen, Automationen über
"Automation erstellen → Als YAML bearbeiten". `notify.mobile_app_dein_handy`
durch das eigene Benachrichtigungsziel ersetzen.

| Datei | Inhalt |
|---|---|
| [`cards/aktuelles_essen.yaml`](examples/cards/aktuelles_essen.yaml) | Bestelltes Gericht heute bzw. ab 14 Uhr für den nächsten Schultag, mit passender Überschrift |
| [`cards/heute_verfuegbar.yaml`](examples/cards/heute_verfuegbar.yaml) | Alle Gerichte dieses Tags, bestelltes markiert |
| [`cards/menueplan_liste.yaml`](examples/cards/menueplan_liste.yaml) | Alle kommenden Tage mit allen Gerichten und Preisen |
| [`cards/menueplan_tabelle.yaml`](examples/cards/menueplan_tabelle.yaml) | Kompakte Tabelle: ein Tag pro Zeile, bestelltes Gericht oder Warnung |
| [`cards/status_kompakt.yaml`](examples/cards/status_kompakt.yaml) | Tile-Karten für Status und Vorbestellungen, Warnung nur bei Bedarf |
| [`automations/erinnerung_nicht_bestellt.yaml`](examples/automations/erinnerung_nicht_bestellt.yaml) | Erinnerung vor der Bestellfrist (wie der Blueprint, als feste Automation) |
| [`automations/morgens_gericht.yaml`](examples/automations/morgens_gericht.yaml) | Morgens Nachricht, was heute bestellt ist |
| [`automations/wochenplan_sonntag.yaml`](examples/automations/wochenplan_sonntag.yaml) | Sonntagabends Wochenübersicht mit fehlenden Bestellungen |

Zu den Karten: Die Sensor-*Zustände* sind bewusst kurz (z.B. "10 Tage" bei
`sensor.schulessen_menueplan`), die Gerichte stecken in den Attributen `days`
bzw. `options`. Die `title:`-Zeile einer Markdown-Karte wird nicht templated,
eine wechselnde Überschrift muss deshalb in `content` stehen. `date` ist
ISO-Format (`YYYY-MM-DD`) und lässt sich mit
`strptime(d, '%Y-%m-%d').strftime('%d.%m.%Y')` umformatieren.

## Tage ohne Mensaverpflegung

Ist an einem Tag keine Schule, schreibt das Portal in jede Menü-Spalte z.B.
"keine Mensaverpflegung". Solche Einträge gelten nicht als Gericht: Der Tag
hat dann keine Angebote, wird bei "nächster Schultag" übersprungen und löst
**keine** "nicht bestellt"-Warnung aus. Im Attribut `days` von
`sensor.schulessen_menueplan` taucht der Tag trotzdem auf, mit leeren
`options` und dem Hinweistext im Feld `note`.

Erkannt werden Texte wie "keine Mensaverpflegung", "kein Essen/Angebot",
"geschlossen", "Ferien", "Feiertag" oder "Speiseplan folgt". Zeigt das Portal
einen anderen Text (z.B. für eine Woche, deren Speiseplan noch nicht steht)
und wird dafür trotzdem gewarnt, hilft das Debug-Log: Es enthält für jede
Spalte den gelesenen Text.

```yaml
logger:
  logs:
    custom_components.cantina: debug
```

## Hinweise / Grenzen

- Die Menüplan-Daten werden aus einem serverseitig gerenderten HTML-Fragment
  geparst (es gibt keine offizielle/dokumentierte JSON-API für den
  Menüplan). Ändert OPC AG das Frontend grundlegend, kann das Parsing
  brechen – bitte in diesem Fall ein Issue öffnen.
- Mit Login getestet ist bisher nur die Instanz der Stadt Paderborn, siehe
  [Kompatible Instanzen](#kompatible-instanzen). Rückmeldungen zu anderen
  Städten/Domains sind willkommen.

## Umstieg von `schulessen_lspb`

Die Domain hat sich geändert, Home Assistant sieht `cantina` daher als neue
Integration. Einmalig:

1. In HACS das alte Repository entfernen (bzw. die Custom-Repository-URL auf
   `https://github.com/redeye86/ha-cantina` ändern) und "Cantina – Schul- und
   Kantinenessen (OPC)" installieren.
2. Unter Geräte & Dienste die alte Integration "Schulessen (OPC WebApp)"
   löschen, danach `custom_components/schulessen_lspb` entfernen und Home
   Assistant neu starten.
3. "Cantina" mit denselben Zugangsdaten neu einrichten.

Die meisten Entity-IDs bleiben dieselben. Geändert haben sich:

| alt | neu |
|---|---|
| Action `schulessen_lspb.refresh` | `cantina.refresh` |
| `sensor.schulessen_menuplan` | `sensor.schulessen_menueplan` |
| `sensor.schulessen_nachster_schultag` | `sensor.schulessen_naechster_schultag` |

Die alten IDs entstanden aus den Anzeigenamen, die neuen sind fest
vorgegeben. Automationen und Karten, die diese Namen nutzen, anpassen oder
die neuen Entities in Home Assistant auf die alte ID umbenennen.

## Lizenz

MIT
