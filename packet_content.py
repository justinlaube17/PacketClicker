"""Spielinhalte, Schwellenwerte und Parameter für die sechs Minispiele."""

from packet_art import (
    BLUE_C,
    CYAN_C,
    DIM,
    GOLD,
    GREEN_C,
    ORANGE_C,
    PURPLE_C,
    RED_C,
    RFC_COL,
)

RESOLUTIONS = [(1280, 720), (1600, 900), (1920, 1080)]
FPS_LIMITS = [30, 60, 120, 144, 0]
PRESTIGE_TARGET = 1_000_000_000
ASCENSION_MS = 2400
MAX_PRESTIGE_MULT = 1e240


def fmt(n):
    """Kompakte Werte mit deutschem Dezimaltrennzeichen."""
    if 0 < abs(n) < 0.005:
        return "<0,01" if n > 0 else ">−0,01"
    if abs(n) >= 1e21:
        return f"{n:.2e}".replace(".", ",")
    for div, suffix in (
        (1e18, "Trio."),
        (1e15, "Brd."),
        (1e12, "Bio."),
        (1e9, "Mrd."),
        (1e6, "Mio."),
        (1e3, "K"),
    ):
        if abs(n) >= div:
            part = f"{n / div:.2f}".rstrip("0").rstrip(".")
            return part.replace(".", ",") + " " + suffix
    return f"{n:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def fmt_dur(secs) -> str:
    secs = int(secs)
    h, m, s = secs // 3600, (secs % 3600) // 60, secs % 60
    if h > 0:
        return f"{h}h {m}m"
    if m > 0:
        return f"{m}m {s}s"
    return f"{s}s"


# ── Upgrade-Definitionen ──────────────────────────────────────────────
# Käufliche Netzwerk-Tiers, aufsteigend sortiert (Reihenfolge = Shop-Reihenfolge
# und bestimmt is_challenge_available). Jeder Eintrag:
#   id          eindeutiger Schlüssel (Save, owned-Dict, TIER_CHALLENGE)
#   name        Anzeigename im Shop
#   abbr        Kürzel fürs Badge (2–3 Zeichen)
#   col         Tier-Farbe (Akzente/Badge)
#   desc        Einzeiler unter dem Namen
#   base_price  Grundpreis; effektiver Preis = base_price * 1.20**owned
#   pps         Pakete/s pro Exemplar (vor Multiplikatoren)
#   cdn         optional True → profitiert vom Anycast-Forschungsbonus (cdn_mult)
UPGRADES = [
    {
        "id": "hub",
        "name": "Hub",
        "abbr": "HUB",
        "col": DIM,
        "desc": "Sendet Daten an alle Anschlüsse.",
        "base_price": 50,
        "pps": 0.5,
    },
    {
        "id": "switch",
        "name": "Switch",
        "abbr": "SW",
        "col": BLUE_C,
        "desc": "Leitet Daten gezielt an die richtige MAC-Adresse.",
        "base_price": 400,
        "pps": 3,
    },
    {
        "id": "router",
        "name": "Router",
        "abbr": "RT",
        "col": CYAN_C,
        "desc": "Verbindet verschiedene IP-Netze.",
        "base_price": 3500,
        "pps": 15,
    },
    {
        "id": "firewall",
        "name": "Firewall",
        "abbr": "FW",
        "col": RED_C,
        "desc": "Prüft Verbindungen und filtert Datenpakete.",
        "base_price": 30000,
        "pps": 70,
    },
    {
        "id": "dns",
        "name": "DNS-Server",
        "abbr": "DNS",
        "col": GREEN_C,
        "desc": "Übersetzt Domainnamen in IP-Adressen.",
        "base_price": 250000,
        "pps": 280,
    },
    {
        "id": "loadbal",
        "name": "Load Balancer",
        "abbr": "LB",
        "col": ORANGE_C,
        "desc": "Verteilt Anfragen auf mehrere Server.",
        "base_price": 2000000,
        "pps": 1200,
    },
    {
        "id": "cdn",
        "name": "CDN-Node",
        "abbr": "CDN",
        "col": GOLD,
        "desc": "Hält Inhalte in der Nähe der Nutzer bereit.",
        "base_price": 18000000,
        "pps": 5000,
        "cdn": True,
    },
    {
        "id": "datacenter",
        "name": "Rechenzentrum",
        "abbr": "DC",
        "col": PURPLE_C,
        "desc": "Versorgt und kühlt ganze Serverreihen.",
        "base_price": 150000000,
        "pps": 20000,
    },
    {
        "id": "cloud",
        "name": "Cloud-Region",
        "abbr": "CLD",
        "col": CYAN_C,
        "desc": "Passt die Rechenleistung an die Nachfrage an.",
        "base_price": 1500000000,
        "pps": 85000,
        "cdn": True,
    },
    {
        "id": "asn",
        "name": "Autonomes System",
        "abbr": "ASN",
        "col": CYAN_C,
        "desc": "Bestimmt eigene Routen im Internet.",
        "base_price": 15000000000,
        "pps": 400000,
    },
    {
        "id": "ixp",
        "name": "Internet Exchange",
        "abbr": "IXP",
        "col": BLUE_C,
        "desc": "Verbindet unabhängige Netze direkt.",
        "base_price": 150000000000,
        "pps": 1800000,
    },
    {
        "id": "tier1",
        "name": "Tier-1 Carrier",
        "abbr": "T1",
        "col": ORANGE_C,
        "desc": "Erreicht alle Netze ohne bezahlten Transit.",
        "base_price": 1500000000000,
        "pps": 8000000,
    },
    {
        "id": "subsea",
        "name": "Seekabel-System",
        "abbr": "SEA",
        "col": CYAN_C,
        "desc": "Verbindet Kontinente über Glasfasern.",
        "base_price": 15000000000000,
        "pps": 36000000,
    },
    {
        "id": "satellite",
        "name": "Satelliten-Mesh",
        "abbr": "SAT",
        "col": GOLD,
        "desc": "Erreicht entlegene Orte aus dem Erdorbit.",
        "base_price": 150000000000000,
        "pps": 160000000,
        "cdn": True,
    },
    {
        "id": "quantum",
        "name": "Quanten-Backbone",
        "abbr": "QBB",
        "col": PURPLE_C,
        "desc": "Verknüpft Knoten über Quantenkanäle.",
        "base_price": 1500000000000000,
        "pps": 720000000,
    },
]

# ── Forschungs-Definitionen ───────────────────────────────────────────
# Einmalige, mit RFC-Punkten freischaltbare Knoten in einem Baum (3 Spalten ×
# Tier-Reihen). Erforschte Effekte sind dauerhaft und überleben Prestige.
#   id          eindeutiger Schlüssel (Save: research_done-Set)
#   name/col    Anzeige
#   cost        RFC-Kosten (einmalig)
#   prereqs     Liste von ids, die zuerst erforscht sein müssen
#   pos         (Spalte 0–2, Reihe 0..N) — bestimmt Position und Tier-Label.
#               Reihen > 4 laufen bei 1280×720 unten aus dem Bild.
#   desc        Effekt-Text
#   effect      Key aus Game._compute_fx() (z.B. "pps_mult", "rfc_mult", …)
#   val         Multiplikator/Wert, der auf fx[effect] multipliziert wird
RESEARCH = [
    # Tier 1 – Grundlagen
    {
        "id": "osi",
        "name": "OSI-Modell",
        "col": BLUE_C,
        "cost": 5,
        "prereqs": [],
        "pos": (0, 0),
        "desc": "+15 % Pakete/Klick",
        "effect": "click_mult",
        "val": 1.15,
    },
    {
        "id": "subnet",
        "name": "Subnetting",
        "col": CYAN_C,
        "cost": 5,
        "prereqs": [],
        "pos": (1, 0),
        "desc": "+15 % Pakete/s",
        "effect": "pps_mult",
        "val": 1.15,
    },
    {
        "id": "arp",
        "name": "ARP-Caching",
        "col": GREEN_C,
        "cost": 8,
        "prereqs": [],
        "pos": (2, 0),
        "desc": "+20 % Pakete/Klick",
        "effect": "click_mult",
        "val": 1.20,
    },
    # Tier 2 – Protokolle
    {
        "id": "qos",
        "name": "QoS",
        "col": ORANGE_C,
        "cost": 22,
        "prereqs": ["osi"],
        "pos": (0, 1),
        "desc": "+35 % Pakete/Klick",
        "effect": "click_mult",
        "val": 1.35,
    },
    {
        "id": "ospf",
        "name": "OSPF",
        "col": CYAN_C,
        "cost": 22,
        "prereqs": ["subnet"],
        "pos": (1, 1),
        "desc": "+30 % Pakete/s",
        "effect": "pps_mult",
        "val": 1.30,
    },
    {
        "id": "vpn",
        "name": "VPN-Tunnel",
        "col": PURPLE_C,
        "cost": 30,
        "prereqs": ["subnet", "arp"],
        "pos": (2, 1),
        "desc": "+25 % alle Pakete",
        "effect": "all_mult",
        "val": 1.25,
    },
    # Tier 3 – Infrastruktur
    {
        "id": "bgpcom",
        "name": "BGP Communities",
        "col": ORANGE_C,
        "cost": 55,
        "prereqs": ["ospf"],
        "pos": (0, 2),
        "desc": "−50 % Stördauer",
        "effect": "neg_dur",
        "val": 0.50,
    },
    {
        "id": "mpls",
        "name": "MPLS",
        "col": GOLD,
        "cost": 60,
        "prereqs": ["ospf"],
        "pos": (1, 2),
        "desc": "+70 % Pakete/s",
        "effect": "pps_mult",
        "val": 1.70,
    },
    {
        "id": "zerotrust",
        "name": "Zero Trust",
        "col": RED_C,
        "cost": 75,
        "prereqs": ["vpn"],
        "pos": (2, 2),
        "desc": "−60 % Störwirkung",
        "effect": "neg_eff",
        "val": 0.40,
    },
    # Tier 4 – Hyperscale
    {
        "id": "anycast",
        "name": "Anycast",
        "col": CYAN_C,
        "cost": 110,
        "prereqs": ["mpls", "qos"],
        "pos": (0, 3),
        "desc": "+120 % auf 3 Typen",
        "detail": "+120 % für CDN, Cloud und Satelliten",
        "effect": "cdn_mult",
        "val": 2.20,
    },
    {
        "id": "sdwan",
        "name": "SD-WAN",
        "col": CYAN_C,
        "cost": 130,
        "prereqs": ["mpls", "zerotrust"],
        "pos": (1, 3),
        "desc": "+90 % alle Pakete",
        "effect": "all_mult",
        "val": 1.90,
    },
    {
        "id": "hyperscale",
        "name": "Hyperscale",
        "col": GOLD,
        "cost": 220,
        "prereqs": ["anycast", "sdwan"],
        "pos": (2, 3),
        "desc": "Aufstieg mit ×3",
        "effect": "prestige_bonus",
        "val": 1.50,
    },
    # Tier 5 – Betrieb & Automation (zweiter Ast)
    {
        "id": "monitoring",
        "name": "Monitoring",
        "col": GREEN_C,
        "cost": 320,
        "prereqs": ["anycast"],
        "pos": (0, 4),
        "desc": "+60 % RFC/s",
        "effect": "rfc_mult",
        "val": 1.60,
    },
    {
        "id": "automation",
        "name": "Automation",
        "col": CYAN_C,
        "cost": 380,
        "prereqs": ["sdwan"],
        "pos": (1, 4),
        "desc": "Offline-Ertrag ×2",
        "effect": "offline_mult",
        "val": 2.00,
    },
    {
        "id": "keepalive",
        "name": "Keepalive",
        "col": ORANGE_C,
        "cost": 480,
        "prereqs": ["hyperscale"],
        "pos": (2, 4),
        "desc": "Handshake-Bonus ×2",
        "effect": "hs_mult",
        "val": 2.00,
    },
]

# ── RFC-Shop: wiederholbare, skalierende Upgrades ─────────────────────
# Im Gegensatz zu den einmaligen Forschungsknoten beliebig oft kaufbar;
# Kosten steigen je Stufe. Permanenter RFC-Langzeit-Sink, überlebt Prestige.
# Stufen liegen in Game.rfc_upgrades (id -> Level). Effekte sind NICHT
# automatisch — jeder Eintrag braucht zusätzlich Code (Multiplikator in
# _compute_fx oder aktiver Effekt in Game.update()).
RFC_OC_STEP = 0.05  # +5% Klick/Stufe  (overclock → fx["click_mult"])
RFC_PP_STEP = 0.05  # +5% pps/Stufe    (pipelining → fx["pps_mult"])
RFC_AUTO_STEP = 0.5  # +0,5 automatische Klicks/s je Stufe (autoresolver, in update)

# Schema: id, name, col, desc, base (Kosten Stufe 0), mult (Kostenfaktor/Stufe).
# Kosten Stufe n = int(base * mult**n).
RFC_SHOP = [
    {
        "id": "overclock",
        "name": "Overclock",
        "col": GREEN_C,
        "desc": "+5 % Pakete/Klick je Stufe",
        "base": 25,
        "mult": 1.55,
    },
    {
        "id": "pipelining",
        "name": "Pipelining",
        "col": CYAN_C,
        "desc": "+5 % Pakete/s je Stufe",
        "base": 25,
        "mult": 1.55,
    },
    {
        "id": "autoresolver",
        "name": "Auto-Resolver",
        "col": ORANGE_C,
        "desc": "+0,5 automatische Klicks/s je Stufe",
        "base": 40,
        "mult": 1.70,
    },
]

# ── Ereignisse ────────────────────────────────────────────────────────
# Zufällige, zeitlich begrenzte Buffs/Debuffs. Game.update() zieht eins und
# setzt game.event + event_until. Schema:
#   id/name/col/desc  Anzeige
#   dur               Dauer in Sekunden (negative Events ggf. via neg_dur gekürzt)
#   pps_m             Multiplikator auf Pakete/s; pps_m < 0 = aktiver Diebstahl
#                     (Anteil von raw_pps wird pro Sekunde abgezogen)
#   clk_m             Multiplikator auf Klick-Power
#   negative          True → zählt als negativ (Forschung neg_dur/neg_eff greift)
EVENTS = [
    {
        "id": "ddos",
        "name": "DDoS-Angriff!",
        "col": RED_C,
        "dur": 15,
        "desc": "Pakete/s auf 25% reduziert.",
        "pps_m": 0.25,
        "clk_m": 1.0,
        "negative": True,
    },
    {
        "id": "bgp",
        "name": "BGP-Hijack!",
        "col": RED_C,
        "dur": 12,
        "desc": "Nur 30 % der Pakete kommen an.",
        "pps_m": 0.30,
        "clk_m": 0.3,
        "negative": True,
    },
    {
        "id": "maint",
        "name": "Wartungsfenster",
        "col": ORANGE_C,
        "dur": 8,
        "desc": "Auto-Routing pausiert.",
        "pps_m": 0.0,
        "clk_m": 1.0,
        "negative": True,
    },
    {
        "id": "flood",
        "name": "Paketflut!",
        "col": GREEN_C,
        "dur": 20,
        "desc": "Doppelte Pakete/s!",
        "pps_m": 2.0,
        "clk_m": 1.0,
        "negative": False,
    },
    {
        "id": "peering",
        "name": "Peering-Deal!",
        "col": CYAN_C,
        "dur": 15,
        "desc": "Neuer Uplink — 3x Pakete/s!",
        "pps_m": 3.0,
        "clk_m": 1.0,
        "negative": False,
    },
    {
        "id": "cache",
        "name": "Cache-Hit-Storm!",
        "col": BLUE_C,
        "dur": 12,
        "desc": "5x Klick-Bonus!",
        "pps_m": 1.0,
        "clk_m": 5.0,
        "negative": False,
    },
    {
        "id": "zeroday",
        "name": "Zero-Day-Exploit!",
        "col": RED_C,
        "dur": 8,
        "desc": "Pakete werden aktiv gestohlen!",
        "pps_m": -0.05,
        "clk_m": 1.0,
        "negative": True,
    },
]

# ── Event-Entscheidungen ──────────────────────────────────────────────
# Manche Ereignisse stellen dich vor eine Wahl mit Trade-off, statt einfach
# zu passieren. Liegt offen in game.event_choice (blockt Klicks bis zur Wahl);
# Game.resolve_event_choice(i) wendet das gewählte outcome an. Schema:
#   id/name/col/desc  Anzeige
#   options           genau 2 (UI erwartet 2): je {label, desc, outcome}
#   outcome           optionale Keys:
#                       rfc_cost  RFC sofort abziehen
#                       cost_pct  Anteil der Pakete sofort abziehen (0..1)
#                       event     ein EVENTS-förmiges Dict, das aktiv wird
#                       zeroday_risk  Risiko eines späteren Zero-Day-Events
CHOICE_EVENT_PROB = 0.5  # Anteil der Ereignisse, die zur Entscheidung werden

EVENT_BY_ID = {event["id"]: event for event in EVENTS}
CHOICE_EVENTS = [
    {
        "id": "ddos_choice",
        "name": "DDoS-Angriff erkannt",
        "col": RED_C,
        "desc": "Dein Netz wird mit Anfragen überflutet. Wie reagierst du?",
        "options": [
            {
                "label": "Scrubbing-Center",
                "desc": "Zahle 8 RFC und blockiere den Angriff vollständig.",
                "outcome": {"rfc_cost": 8.0},
            },
            {
                "label": "Aushalten",
                "desc": "Der Angriff drosselt die Hardware.",
                "outcome": {"event": EVENT_BY_ID["ddos"]},
            },
        ],
    },
    {
        "id": "peer_choice",
        "name": "Peering-Angebot",
        "col": CYAN_C,
        "desc": "Ein Anbieter verspricht eine schnellere Verbindung gegen Vorauszahlung.",
        "options": [
            {
                "label": "Deal annehmen",
                "desc": "Tausche Pakete gegen schnellere Hardware.",
                "outcome": {"cost_pct": 0.20, "event": EVENT_BY_ID["peering"]},
            },
            {"label": "Ablehnen", "desc": "Nichts passiert.", "outcome": {}},
        ],
    },
    {
        "id": "patch_choice",
        "name": "Sicherheitsupdate verfügbar",
        "col": ORANGE_C,
        "desc": "Ein kritischer Patch ist da. Jetzt installieren oder warten?",
        "options": [
            {
                "label": "Wartungsfenster",
                "desc": "Deine Hardware pausiert 8 Sekunden.",
                "outcome": {"event": EVENT_BY_ID["maint"]},
            },
            {
                "label": "Verschieben",
                "desc": "8 % Risiko für eine Störung in 12 Sekunden.",
                "outcome": {"zeroday_risk": 0.08},
            },
        ],
    },
]

# ── Offline-Progress ──────────────────────────────────────────────────
OFFLINE_MIN_SECS = 60  # erst ab 1 min Abwesenheit anrechnen
OFFLINE_CAP_SECS = 8 * 3600  # max. 8 h werden gutgeschrieben

# ── Achievement-Toasts ────────────────────────────────────────────────
ACH_TOAST_MS = 3600  # Anzeigedauer einer Benachrichtigung (ms)

# ── Achievements ──────────────────────────────────────────────────────
# Game._sync_achievements() prüft jeden Frame alle Einträge; neu erfüllte
# landen in game.achievements (Set von ids) und lösen einen Toast aus.
# Schema: id, name, col, desc, check (Callable g -> bool). Einmal erreicht,
# bleiben sie dauerhaft (überleben Prestige). check muss billig + seiteneffektfrei
# sein (läuft 60×/s).
ACHIEVEMENTS = [
    {
        "id": "first_click",
        "name": "Erstes Paket",
        "col": GREEN_C,
        "desc": "Generiere dein erstes Paket.",
        "check": lambda g: g.total_clicks >= 1,
    },
    {
        "id": "click_500",
        "name": "Klick-Maschine",
        "col": GREEN_C,
        "desc": "500 manuelle Klicks.",
        "check": lambda g: g.total_clicks >= 500,
    },
    {
        "id": "first_buy",
        "name": "Hardware-Kauf",
        "col": BLUE_C,
        "desc": "Kaufe dein erstes Upgrade.",
        "check": lambda g: any(c > 0 for c in g.owned.values()),
    },
    {
        "id": "round_trip",
        "name": "Weltreise",
        "col": CYAN_C,
        "desc": "Liefere auf allen 14 Routen.",
        "check": lambda g: g.contract is not None and g.contract.completed >= 14,
    },
    {
        "id": "courier",
        "name": "Paketprofi",
        "col": GOLD,
        "desc": "Schließe 100 Aufträge ab.",
        "check": lambda g: g.contract is not None and g.contract.completed >= 100,
    },
    {
        "id": "pkt_1k",
        "name": "Kilo-Traffic",
        "col": CYAN_C,
        "desc": "1.000 Pakete in einem Lauf.",
        "check": lambda g: g.total_packets >= 1_000,
    },
    {
        "id": "pkt_1m",
        "name": "Mega-Traffic",
        "col": CYAN_C,
        "desc": "1 Mio. Pakete in einem Lauf.",
        "check": lambda g: g.total_packets >= 1_000_000,
    },
    {
        "id": "pkt_1b",
        "name": "Giga-Traffic",
        "col": GOLD,
        "desc": "1 Mrd. Pakete in einem Lauf.",
        "check": lambda g: g.total_packets >= 1_000_000_000,
    },
    {
        "id": "all_tiers",
        "name": "Full Stack",
        "col": PURPLE_C,
        "desc": "Besitze alle 15 Gerätetypen.",
        "check": lambda g: all(g.owned.get(u["id"], 0) > 0 for u in UPGRADES),
    },
    {
        "id": "researcher",
        "name": "RFC-Leser",
        "col": RFC_COL,
        "desc": "Schließe deine erste Forschung ab.",
        "check": lambda g: len(g.research_done) >= 1,
    },
    {
        "id": "full_research",
        "name": "Standardisiert",
        "col": RFC_COL,
        "desc": "Erforsche alle Technologien.",
        "check": lambda g: len(g.research_done) >= len(RESEARCH),
    },
    {
        "id": "combo_5",
        "name": "Handshake-Held",
        "col": GOLD,
        "desc": "Schaffe fünf Handshakes in Folge.",
        "check": lambda g: g.best_combo >= 5,
    },
    {
        "id": "mg_win",
        "name": "Prüfung bestanden",
        "col": ORANGE_C,
        "desc": "Gewinne dein erstes Minispiel.",
        "check": lambda g: g.minigames_won >= 1,
    },
    {
        "id": "prestige_1",
        "name": "Aufgestiegen",
        "col": GOLD,
        "desc": "Steige zum ersten Mal auf.",
        "check": lambda g: g.prestige >= 1,
    },
    {
        "id": "prestige_5",
        "name": "Serien-Aufsteiger",
        "col": GOLD,
        "desc": "Erreiche die 5. Prestigestufe.",
        "check": lambda g: g.prestige >= 5,
    },
]

# ── TCP-Handshake (Wire + Paket) ──────────────────────────────────────
HS_TRAVEL_MS = 1600  # ms pro Phase (Paket-Flugzeit)
HS_PACKET_HIT = 22  # Klick-Toleranz (Hitbox-Radius)
HS_HITZONE_W = 110  # Sweet-Spot-Breite (mittig, fuer PERFECT)
HS_NEXT_MIN = 35_000  # ms bis naechste Chance (Min)
HS_NEXT_MAX = 70_000  # ms bis naechste Chance (Max)
HS_RETRY_DELAY = 18_000  # ms Cooldown nach Fehlschlag
HS_MIN_TOTAL = 100  # erst ab so vielen Total-Paketen
HS_BONUS_SECS = 30  # Reward = pps * BONUS_SECS
HS_BONUS_MIN = 50  # Sockelbetrag, falls pps niedrig
HS_COMBO_STEP = 0.25  # +25 % Bonus pro Combo-Stufe
HS_COMBO_CAP = 2.5  # Combo-Multiplikator max
HS_PERFECT_BUFF_MS = 5000  # Dauer des x2-Klick-Buffs bei 3x PERFECT
HS_PERFECT_BUFF_MULT = 2.0  # Klick-Multiplikator-Wert

# ── Minigames (Tier-Unlock-Challenges) ────────────────────────────────
MG_PANEL_W = 680
MG_PANEL_H = 480
MG_FAIL_COST = 0.25  # 25% der Pakete bei Niederlage
MG_COOLDOWN_MS = 15_000  # 15s Sperre nach Niederlage
MG_RESULT_DELAY = 1500  # ms Sichtbarkeit der Win/Lose-Anzeige

# Frame-Forwarder Parameter
MG_FF_GOAL = 10
MG_FF_LIVES = 3
MG_FF_PORTS = ["A", "B", "C"]
MG_FF_FALL_BASE = 2400  # ms Fallzeit bei Score 0
MG_FF_FALL_MIN = 600  # ms Fallzeit am Ende (Score nahe Goal)
MG_FF_FALL_CURVE = 1.9  # Exponent: >1 = beschleunigt gegen Ende staerker
MG_FF_RESPAWN_BASE = 320  # ms Pause zwischen Frames bei Score 0
MG_FF_RESPAWN_MIN = 90  # ms Pause am Ende
MG_FF_ARENA_H = 240
MG_FF_FRAME_H = 44

# Cable-Patch Parameter (Hub-Challenge)
MG_CP_LIVES = 2
MG_CP_PICK_R = 22  # Klick-Toleranz fuer Plug-Pickup
MG_CP_SNAP_R = 34  # Snap-Radius zum Port beim Loslassen
MG_CP_PLUG_R = 11  # Visueller Plug-Radius
MG_CP_ROW_GAP = 80
MG_CP_TOP_OFFSET = 175  # y-Offset 1. Zeile relativ zum Panel
MG_CP_TIME_MS = 25_000  # Zeitlimit pro Versuch

# Knoten-Bänder: 4 vertikale Bänder zwischen Anchor und Slot.
# An jedem Band wird eine Y-Permutation der drei Kabel angefahren → Mehrfach-Crossings.
MG_CP_BAND_FRACS = [0.18, 0.40, 0.62, 0.84]
MG_CP_JITTER_Y = 22  # Max Y-Versatz pro Wegpunkt
MG_CP_SEG_PTS = 14  # Catmull-Rom Samples pro Segment

# Route-Table Racer Parameter
MG_RT_GOAL = 10
MG_RT_LIVES = 3
MG_RT_TIME_MS = 3500  # Startzeit pro Paket (ms)
MG_RT_TIME_MIN = 1200  # Mindestzeit pro Paket

# Packet Inspector (Firewall-Challenge)
MG_PI_GOAL = 12
MG_PI_LIVES = 3
MG_PI_TIME_BASE = 6000  # ms pro Paket am Anfang
MG_PI_TIME_MIN = 2500  # untere Schranke
MG_PI_TIME_STEP = 150  # ms speedup je korrektem Hit
MG_PI_INTRO_BONUS = 3000  # erstes Paket bekommt extra Zeit
MG_PI_FLASH_MS = 850  # Feedback-Pause zwischen Paketen
MG_PI_NEXT_DELAY = 350  # ms Verzögerung bevor neues Paket spawnt

# DNS Resolver (DNS-Challenge) – Zone-Tabelle lesen, richtige IP klicken
MG_DNS_GOAL = 10
MG_DNS_LIVES = 3
MG_DNS_TIME_BASE = 5000  # ms pro Query am Anfang
MG_DNS_TIME_MIN = 2200  # untere Schranke
MG_DNS_ZONE_N = 4  # Eintraege in der Zone = Anzahl Antwortoptionen
DNS_DOMAINS = [
    "api",
    "cdn",
    "mail",
    "shop",
    "auth",
    "db",
    "vpn",
    "ns1",
    "img",
    "chat",
    "blog",
    "git",
]

# Load Balancer (Load-Balancer-Challenge) – Requests auf Pools verteilen
MG_LB_GOAL = 12
MG_LB_LIVES = 3
MG_LB_POOLS = 3
MG_LB_TIME_BASE = 3500  # ms pro Request am Anfang
MG_LB_TIME_MIN = 1600  # untere Schranke
# Selbst im schwersten Durchlauf wird der jeweils leerste Pool vor dem
# Zeitlimit frei. Grenzfall und Annahmen siehe test_challenge_content.py.
MG_LB_DRAIN = 0.0085  # Last/ms passiver Abfluss pro Pool
MG_LB_W_BASE = 22.0  # Basis-Last pro Request
MG_LB_W_STEP = 1.6  # +Last je erledigtem Request
MG_LB_W_JITTER = 4.0  # zufällige Streuung der Last

# Regel-Pool für das Packet-Inspector-Minispiel (Firewall-ACL). _pi_build_rules()
# wählt 3 Regeln (>=1 ALLOW, >=1 DROP). Schema: id, text (Anzeige),
# verdict ("allow"/"drop"), match (Callable Paket-Dict -> bool).
PI_RULES_POOL = [
    {
        "id": "telnet",
        "text": "DROP  ·  TCP an Zielport 23",
        "verdict": "drop",
        "match": lambda p: p["proto"] == "TCP" and p["dst_port"] == 23,
    },
    {
        "id": "rdp",
        "text": "DROP  ·  TCP an Zielport 3389",
        "verdict": "drop",
        "match": lambda p: p["proto"] == "TCP" and p["dst_port"] == 3389,
    },
    {
        "id": "icmp",
        "text": "DROP  ·  ICMP",
        "verdict": "drop",
        "match": lambda p: p["proto"] == "ICMP",
    },
    {
        "id": "privsrc",
        "text": "DROP  ·  Quelle 10.0.0.0/8",
        "verdict": "drop",
        "match": lambda p: p["src_ip"].startswith("10."),
    },
    {
        "id": "web",
        "text": "ALLOW  ·  TCP an Zielport 80 oder 443",
        "verdict": "allow",
        "match": lambda p: p["proto"] == "TCP" and p["dst_port"] in (80, 443),
    },
    {
        "id": "dns",
        "text": "ALLOW  ·  Zielport 53",
        "verdict": "allow",
        "match": lambda p: p["dst_port"] == 53,
    },
    {
        "id": "nmap",
        "text": "DROP  ·  TCP mit SYN+FIN",
        "verdict": "drop",
        "match": lambda p: p["proto"] == "TCP" and p.get("flags") == "SYN+FIN",
    },
]

# Welcher Tier braucht welchen Minigame-Typ, um freigeschaltet zu werden?
# Tiers, die hier NICHT auftauchen, sind automatisch freigeschaltet (sobald
# bezahlbar). Die Reihenfolge in UPGRADES bestimmt das progressive Gating:
# eine Challenge ist erst verfügbar, wenn die vorherige Challenge bestanden ist
# (siehe Game.is_challenge_available). Werte = Minispiel-Typ-Strings, die in
# start_minigame/_update_minigame/draw_minigame behandelt werden müssen.
TIER_CHALLENGE = {
    "hub": "cable_patch",
    "switch": "frame_forwarder",
    "router": "route_table",
    "firewall": "packet_inspector",
    "dns": "dns_resolver",
    "loadbal": "load_balancer",
}
