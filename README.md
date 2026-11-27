# Schulessen (OPC WebApp) – Home Assistant Integration

Liest den Menüplan und den Bestellstatus aus der "OPC WebApp" (z.B.
`schulessen-bestellung.lspb.de` der Stadt Paderborn) aus. Dieses System wird
von OPC AG an viele deutsche Kommunen für die Schulessen-Bestellung
lizenziert – die Basis-URL ist daher konfigurierbar, andere Städte mit dem
gleichen Backend sollten ebenfalls funktionieren.

## Funktionsumfang

Bestellungen sind immer nur bis 15:00 Uhr am Vortag möglich. Deshalb zielen
die Warn-Entities nicht auf "heute" (das ist ja längst fixiert), sondern auf
den **nächsten Schultag** – den Tag, für den man jetzt noch etwas ändern
könnte.

- **`sensor.schulessen_bestellt_heute`** (Anzeigename "Schulessen aktuelles
  Essen") – zeigt bis 14:00 Uhr das heutige bestellte Gericht, danach
  automatisch das des nächsten Schultags (Umschalt-Stunde einstellbar über
  die Integrations-Optionen). Zustand ist nur der Gerichtname; `date`,
  `weekday` und `is_today` liegen als Attribute daneben, damit man sie in
  einer Karte frei formatieren kann, z.B.:

  Achtung: die native `title:`-Zeile einer Markdown-Karte wird NICHT
  templated - eine feste Überschrift wie "Dein Gericht heute" wird also nach
  dem Umschalten falsch. Die Überschrift muss deshalb in `content` selbst
  gebaut werden, z.B. mit `is_today`:

  Das `date`-Attribut ist ISO-Format (`YYYY-MM-DD`); mit `strptime` lässt
  sich das nach `DD.MM.YYYY` umformatieren:

  ```yaml
  type: markdown
  content: >
    {% set s = 'sensor.schulessen_bestellt_heute' %}
    {% set d = strptime(state_attr(s, 'date'), '%Y-%m-%d').strftime('%d.%m.%Y') %}
    ## Dein Gericht {{ 'heute' if state_attr(s, 'is_today') else 'am ' +
    state_attr(s, 'weekday') }} ({{ d }})

    {% for o in state_attr(s, 'options') %}{% if o.ordered %}
    **{{ o.column }}**: {{ o.description }}

    {% endif %}{% endfor %}
  ```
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

## Action: `schulessen_lspb.refresh`

Ruft den Menüplan sofort neu ab, statt auf das reguläre Abfrageintervall zu
warten (Standard: alle 4 Stunden, einstellbar über die Integrations-Optionen).
Damit lässt sich das Intervall bewusst niedrig halten und stattdessen gezielt
kurz vor der 15-Uhr-Bestellgrenze ein frischer Abruf per Automation auslösen.

## Installation über HACS

1. Dieses Repository als "Custom Repository" (Kategorie: Integration) in
   HACS hinzufügen.
2. "Schulessen (OPC WebApp)" installieren, Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → "Schulessen
   (OPC WebApp)" suchen.
4. Kartennummer und Passwort eingeben (dieselben Zugangsdaten wie auf der
   Bestellseite). Basis-URL nur ändern, falls eine andere Stadt/Domain
   genutzt wird.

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

Die folgende Liste ist **nicht vollständig**. Sie enthält Instanzen, die
öffentlich auffindbar sind und technisch zur WebApp passen (Stand November
2026). Mit Login getestet ist bisher nur Paderborn. Rückmeldungen zu
weiteren Instanzen sind willkommen, gerne als Issue.

Legende: ✅ öffentlicher Speiseplan wird vom Parser gelesen · 🔒 Speiseplan
nur nach Login sichtbar · ○ öffentlich keine Angebote sichtbar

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

## Beispiel-Automation

Ruft kurz vor der Bestellgrenze (15:00 Uhr) frische Daten ab und warnt, falls
für den nächsten Schultag noch nichts bestellt wurde:

```yaml
alias: Erinnerung Schulessen nicht bestellt
trigger:
  - platform: time
    at: "14:45:00"
action:
  - service: schulessen_lspb.refresh
  - delay: "00:00:05"
  - condition: state
    entity_id: binary_sensor.schulessen_nicht_bestellt
    state: "on"
  - service: notify.mobile_app_dein_handy
    data:
      title: "Schulessen"
      message: "Für den nächsten Schultag wurde noch nichts bestellt!"
```

## Menüplan auf dem Dashboard anzeigen

Die Sensor-*Zustände* (z.B. "10 Tage" bei `sensor.schulessen_menueplan`) sind
bewusst kurz gehalten – Home-Assistant-Zustände sind für kurze Werte gedacht.
Die eigentlichen Gerichte mit Datum stecken im Attribut `days` und lassen
sich z.B. mit einer Markdown-Karte anzeigen:

```yaml
type: markdown
title: Schulessen Menüplan
content: >
  {% for day in state_attr('sensor.schulessen_menueplan', 'days') %}
  **{{ day.weekday }}, {{ day.date }}**
  {% if day.note %}- _{{ day.note }}_{% endif %}
  {% for o in day.options %}
  - {{ '✅' if o.ordered else '▫️' }} {{ o.column }}: {{ o.description }} ({{ o.price }})
  {% endfor %}

  {% endfor %}
```

Für nur das heutige (bereits bestellte) Gericht direkt als Zustand reicht
`sensor.schulessen_bestellt_heute` bzw. für den nächsten Schultag
`sensor.schulessen_naechster_schultag` – beide zeigen den Gerichtnamen
direkt als Zustand, nicht als Zahl. Wollen Sie stattdessen *alle* heute
verfügbaren Gerichte (nicht nur das bestellte) sehen, nutzen Sie das
`options`-Attribut von `sensor.schulessen_bestellt_heute`:

```yaml
type: markdown
title: Heute verfügbar
content: >
  {% for o in state_attr('sensor.schulessen_bestellt_heute', 'options') %}
  - {{ '✅' if o.ordered else '▫️' }} {{ o.column }}: {{ o.description }} ({{ o.price }})
  {% endfor %}
```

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
    custom_components.schulessen_lspb: debug
```

## Hinweise / Grenzen

- Die Menüplan-Daten werden aus einem serverseitig gerenderten HTML-Fragment
  geparst (es gibt keine offizielle/dokumentierte JSON-API für den
  Menüplan). Ändert OPC AG das Frontend grundlegend, kann das Parsing
  brechen – bitte in diesem Fall ein Issue öffnen.
- Mit Login getestet ist bisher nur die Instanz der Stadt Paderborn, siehe
  [Kompatible Instanzen](#kompatible-instanzen). Rückmeldungen zu anderen
  Städten/Domains sind willkommen.

## Lizenz

MIT
