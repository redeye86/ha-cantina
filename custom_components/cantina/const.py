"""Constants for the Cantina – Schul- und Kantinenessen (OPC) integration."""

DOMAIN = "cantina"

CONF_KARTENNUMMER = "kartennummer"
CONF_BASE_URL = "base_url"
CONF_MANDANT = "mandant"

# Name of the person/child; becomes the entry title and device name.
DEFAULT_NAME = "Schulessen"

# Publicly findable OPC WebApp instances offered in the config flow dropdown
# (same list as the README table). Any other address can still be typed in.
# (name, base URL, tested with a real login)
KNOWN_INSTANCES: tuple[tuple[str, str, bool], ...] = (
    ("Stadt Paderborn", "https://schulessen-bestellung.lspb.de", True),
    ("Stadt Ibbenbüren", "https://ibbenbueren.ddns.opc-asp.de", False),
    ("Stadt Heidelberg", "https://heidelberg.ddns.opc-asp.de", False),
    ("Stadt Hückelhoven", "https://hueckelhoven.ddns.opc-asp.de", False),
    ("Kreisverwaltung Germersheim", "https://kv-germersheim.ddns.opc-asp.de", False),
    ("Bad Driburg", "https://bad-driburg.ddns.opc-asp.de", False),
    ("Spelle", "https://spelle.ddns.opc-asp.de", False),
    ("KV Südwestpfalz", "https://kv-swp.ddns.opc-asp.de", False),
    ("KVLH", "https://www.opc-asp.de/kvrpk", False),
    ("Franz-Stock-Gymnasium Arnsberg", "https://fsg-arnsberg.ddns.opc-asp.de", False),
    ("EG Halle", "https://eg-halle.ddns.opc-asp.de", False),
    ("Staatl. Realschule Coburg II", "https://rs-coburg.ddns.opc-asp.de", False),
    ("Schulstiftung Seligenthal", "https://st.dns.opc-asp.de", False),
    ("Mensa KFG Bonn", "https://kfgbonn.ddns.opc-asp.de", False),
    ("Sekundarschule Borchen", "https://sebo.ddns.opc-asp.de", False),
    ("Mensa Altenerding", "https://mensa-altenerding.ddns.opc-asp.de", False),
    ("GeS Mittelkreis Goch", "https://ges-mittelkreis-goch.ddns.opc-asp.de", False),
    ("FPS-Catering", "https://fps-catering.ddns.opc-asp.de", False),
    ("Partyfeuerwehr", "https://partyfeuerwehr.ddns.opc-asp.de", False),
    ("Marcus Beran", "https://marcus-beran.ddns.opc-asp.de", False),
    ("HesseWirtschaft GmbH", "https://hessewirtschaft.ddns.opc-asp.de", False),
)
DEFAULT_SCAN_INTERVAL_MINUTES = 240
# Lower bound for the poll interval: protects the portal and keeps a wrong
# password from producing a failed login every few minutes. For a fresh fetch
# right before the ordering deadline use the cantina.refresh action instead.
MIN_SCAN_INTERVAL_MINUTES = 30

# From this hour onwards, the "current meal" sensor switches from today's
# order to the next school day's - ordering closes at 15:00 the day before,
# so shortly before that is when "today" stops being the interesting answer.
CONF_SWITCH_HOUR = "switch_hour"
DEFAULT_SWITCH_HOUR = 14

ATTR_DATE = "date"
ATTR_WEEKDAY = "weekday"
ATTR_OPTIONS = "options"
ATTR_ORDERED = "ordered"
ATTR_PRICE = "price"
ATTR_COLUMN = "column"
ATTR_DESCRIPTION = "description"
