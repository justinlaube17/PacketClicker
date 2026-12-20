"""Aufgaben, Geometrie und Darstellung der sechs Hardware-Minispiele."""

import math
import random

import pygame
from pygame import Rect

from packet_art import (
    BG,
    BLUE_C,
    BORDER,
    CYAN_C,
    DIM,
    GOLD,
    GREEN_C,
    INK,
    ORANGE_C,
    PANEL,
    PANEL_HL,
    RED_C,
    WHITE,
    draw_city,
    mix,
)
from packet_art import HEIGHT as H
from packet_art import WIDTH as W
from packet_content import (
    DNS_DOMAINS,
    MG_CP_ROW_GAP,
    MG_CP_SEG_PTS,
    MG_CP_TIME_MS,
    MG_CP_TOP_OFFSET,
    MG_DNS_GOAL,
    MG_DNS_ZONE_N,
    MG_FF_ARENA_H,
    MG_FF_FRAME_H,
    MG_FF_GOAL,
    MG_FF_PORTS,
    MG_LB_GOAL,
    MG_LB_POOLS,
    MG_PANEL_H,
    MG_PANEL_W,
    MG_PI_GOAL,
    MG_RESULT_DELAY,
    MG_RT_GOAL,
    PI_RULES_POOL,
    TIER_CHALLENGE,
    UPGRADES,
)
from packet_panels import _sheet, icon_button


def _ff_panel_rect():
    px = W // 2 - MG_PANEL_W // 2
    py = H // 2 - MG_PANEL_H // 2
    return px, py


def _ff_arena_rect():
    px, py = _ff_panel_rect()
    return px + 30, py + 108, MG_PANEL_W - 60, MG_FF_ARENA_H


def _ff_columns():
    """Liefert Liste (col_index, x_left, x_right, x_center) — drei Spalten = drei Ports."""
    ax, _, aw, _ = _ff_arena_rect()
    col_w = aw / 3
    return [(i, ax + i * col_w, ax + (i + 1) * col_w, ax + (i + 0.5) * col_w) for i in range(3)]


def _catmull_rom(points, n_per_segment=MG_CP_SEG_PTS):
    """Glatte Kurve durch beliebig viele Wegpunkte (uniform Catmull-Rom)."""
    if len(points) < 2:
        return list(points)
    # Endpunkte gespiegelt anhängen, damit Kurve start/end exakt trifft
    p_start = (2 * points[0][0] - points[1][0], 2 * points[0][1] - points[1][1])
    p_end = (2 * points[-1][0] - points[-2][0], 2 * points[-1][1] - points[-2][1])
    pts = [p_start] + list(points) + [p_end]
    result = []
    for i in range(len(pts) - 3):
        p0, p1, p2, p3 = pts[i], pts[i + 1], pts[i + 2], pts[i + 3]
        for k in range(n_per_segment):
            t = k / n_per_segment
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                (2 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
            )
            y = 0.5 * (
                (2 * p1[1])
                + (-p0[1] + p2[1]) * t
                + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
            )
            result.append((x, y))
    result.append(points[-1])
    return result


def _cp_pc_pos(i):
    px, py = _ff_panel_rect()
    return (px + 95, py + MG_CP_TOP_OFFSET + i * MG_CP_ROW_GAP)


def _cp_port_pos(i):
    px, py = _ff_panel_rect()
    return (px + 555, py + MG_CP_TOP_OFFSET + i * MG_CP_ROW_GAP)


def _cp_slot_pos(i):
    px, py = _ff_panel_rect()
    return (px + 355, py + MG_CP_TOP_OFFSET + i * MG_CP_ROW_GAP)


def _cp_anchor_pos(i):
    x, y = _cp_pc_pos(i)
    return (x + 36, y)


def _cp_socket_pos(i):
    x, y = _cp_port_pos(i)
    return (x - 22, y)


# ── Packet Inspector und Beispieladressen ────────────────────────────


def _example_ip(host=None):
    """IPv4-Adresse aus einem der drei Dokumentationsnetze."""
    subnet = random.choice(("192.0.2", "198.51.100", "203.0.113"))
    return f"{subnet}.{host if host is not None else random.randint(1, 254)}"


def _pi_base_packet():
    """Generiert ein 'neutrales' Paket auf einem Port, der keine Standard-Regel matcht."""
    proto = random.choice(["TCP", "TCP", "TCP", "UDP"])
    p = {
        "proto": proto,
        "src_ip": _example_ip(),
        "src_port": random.randint(1024, 65535),
        "dst_ip": f"10.0.{random.randint(0, 255)}.{random.randint(1, 254)}",
        # Ports die NICHT in einem Standard-Rule sind:
        "dst_port": random.choice([8080, 4444, 5060, 161, 1900, 25, 110, 143, 5432, 6379, 587]),
        "flags": random.choice(["SYN", "ACK", "FIN"]),
    }
    if proto == "UDP":
        p["flags"] = None
    return p


def _pi_apply_rule(p, rule_id):
    """Mutiert p so dass es die genannte Regel matcht."""
    if rule_id == "telnet":
        p["proto"] = "TCP"
        p["dst_port"] = 23
        p["flags"] = "SYN"
    elif rule_id == "rdp":
        p["proto"] = "TCP"
        p["dst_port"] = 3389
    elif rule_id == "icmp":
        p["proto"] = "ICMP"
        p["src_port"] = None
        p["dst_port"] = None
        p["flags"] = None
    elif rule_id == "privsrc":
        p["src_ip"] = (
            f"10.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"
        )
    elif rule_id == "web":
        p["proto"] = "TCP"
        p["dst_port"] = random.choice([80, 443])
    elif rule_id == "dns":
        p["dst_port"] = 53
        p["proto"] = random.choice(["UDP", "TCP"])
        if p["proto"] == "UDP":
            p["flags"] = None
    elif rule_id == "nmap":
        p["proto"] = "TCP"
        p["flags"] = "SYN+FIN"
    # Auch ein ursprünglich als UDP erzeugtes Paket bekommt beim Wechsel
    # zu TCP einen sichtbaren Flag-Wert.
    if p["proto"] == "TCP" and not p["flags"]:
        p["flags"] = "SYN"


def _pi_first_match(p, rules):
    """Liefert (index, rule) oder (-1, None) für default-deny."""
    for i, r in enumerate(rules):
        if r["match"](p):
            return i, r
    return -1, None


def _pi_make_packet(rules, score=0):
    """Übt erst Einzelregeln und Default-DROP, später auch die Reihenfolge."""
    p = _pi_base_packet()
    want = "allow" if random.random() < 0.5 else "drop"
    candidates = [i for i, r in enumerate(rules) if r["verdict"] == want]
    # Rund ein Drittel der DROP-Aufgaben hat keine passende Einzelregel.
    if candidates and (want == "allow" or random.random() >= 1 / 3):
        i = random.choice(candidates)
        first = rules[i]
        selected = [first]
        if score >= 4 and random.random() < 0.5:
            # Quelle und TCP-Flags können zusätzlich zu einer Portregel
            # greifen. Die spätere Regel darf die erste nicht überstimmen.
            extra = [
                r
                for r in rules[i + 1 :]
                if r["verdict"] != want
                and (r["id"] in ("privsrc", "nmap") or first["id"] in ("privsrc", "nmap"))
            ]
            if extra:
                selected.append(random.choice(extra))
        # Erst das Protokoll aus der ALLOW-Portregel setzen, dann ggf.
        # die Quelle oder TCP-Flags der DROP-Regel ergänzen.
        for rule in sorted(selected, key=lambda rule: rule["verdict"] == "drop"):
            _pi_apply_rule(p, rule["id"])
    idx, matched = _pi_first_match(p, rules)
    p["expected"] = matched["verdict"] if matched else "drop"
    p["matched_rule"] = idx
    return p


def _pi_build_rules():
    """Wählt 3 Regeln so, dass mindestens 1 ALLOW und 1 DROP dabei ist."""
    allow = [r for r in PI_RULES_POOL if r["verdict"] == "allow"]
    block = [r for r in PI_RULES_POOL if r["verdict"] == "drop"]
    picked = [random.choice(allow), random.choice(block)]
    remaining = [r for r in PI_RULES_POOL if r not in picked]
    picked.append(random.choice(remaining))
    random.shuffle(picked)
    return picked


# ── Route-Table Racer Helpers ─────────────────────────────────────────

_RT_ROUTES = None


def _rt_routes():
    global _RT_ROUTES
    if _RT_ROUTES is None:
        _RT_ROUTES = [
            {"label": "10.0.0.0/8", "prefix": (10,), "col": CYAN_C},
            {"label": "192.168.0.0/16", "prefix": (192, 168), "col": GREEN_C},
            {"label": "0.0.0.0/0", "prefix": (), "col": ORANGE_C},
        ]
    return _RT_ROUTES


def _rt_match_route(ip_str):
    """Das längste passende Präfix gewinnt, unabhängig von der Zeilenfolge."""
    parts = tuple(int(x) for x in ip_str.split("."))
    routes = _rt_routes()
    matches = (i for i, r in enumerate(routes) if parts[: len(r["prefix"])] == r["prefix"])
    return max(matches, key=lambda i: len(routes[i]["prefix"]))


def _rt_random_ip():
    r = random.random()
    if r < 0.34:
        return f"10.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"
    elif r < 0.67:
        return f"192.168.{random.randint(0, 255)}.{random.randint(1, 254)}"
    else:
        # Auch 192.0.2.x ist möglich: 192 allein genügt nicht für /16.
        return _example_ip()


def _rt_route_rects(px, py):
    btn_y = py + MG_PANEL_H - 140
    btn_h = 62
    usable_w = MG_PANEL_W - 60
    btn_w = (usable_w - 20) // 3
    return [pygame.Rect(px + 30 + i * (btn_w + 10), btn_y, btn_w, btn_h) for i in range(3)]


# ── DNS Resolver Helpers (DNS-Challenge) ──────────────────────────────


def _dns_make_query():
    """Baut eine Zone (Name→IP) + eine Anfrage. options = IPs in zufaelliger
    Reihenfolge, correct = Index der richtigen IP in options."""
    names = random.sample(DNS_DOMAINS, MG_DNS_ZONE_N)
    # Ziehen ohne Zurücklegen vermeidet identische Antwortmöglichkeiten.
    hosts = random.sample(range(1, 255), MG_DNS_ZONE_N)
    zone = [{"name": f"{n}.acme.net", "ip": _example_ip(host)} for n, host in zip(names, hosts)]
    qi = random.randrange(MG_DNS_ZONE_N)
    opts = [z["ip"] for z in zone]
    random.shuffle(opts)
    correct = opts.index(zone[qi]["ip"])
    return {"zone": zone, "name": zone[qi]["name"], "options": opts, "correct": correct}


def _dns_option_rects(px, py):
    """2x2-Raster der Antwort-Buttons (IP-Adressen)."""
    bw = (MG_PANEL_W - 60 - 16) // 2
    bh = 48
    x0 = px + 30
    y0 = py + MG_PANEL_H - 150
    rects = []
    for i in range(MG_DNS_ZONE_N):
        row, col = divmod(i, 2)
        rects.append(pygame.Rect(x0 + col * (bw + 16), y0 + row * (bh + 12), bw, bh))
    return rects


# ── Load Balancer Helpers (Load-Balancer-Challenge) ───────────────────


def _lb_pool_rects(px, py):
    """Drei Backend-Pool-Saeulen (Klick- und Anzeigeflaeche)."""
    gap = 24
    usable = MG_PANEL_W - 60 - gap * (MG_LB_POOLS - 1)
    pw = usable // MG_LB_POOLS
    ph = 200
    y0 = py + 168
    return [pygame.Rect(px + 30 + i * (pw + gap), y0, pw, ph) for i in range(MG_LB_POOLS)]


def _ff_drop_zones():
    """Passive Drop-Slots unter der Arena – spaltenausgerichtet."""
    _, py = _ff_panel_rect()
    btn_y = py + MG_PANEL_H - 100
    btn_h = 50
    zones = []
    for (_, xl, xr, _), port in zip(_ff_columns(), MG_FF_PORTS):
        zones.append((port, pygame.Rect(int(xl) + 10, btn_y, int(xr - xl) - 20, btn_h)))
    return zones


def _pi_button_rects(px, py):
    bw, bh = 260, 56
    allow = pygame.Rect(px + 40, py + 380, bw, bh)
    drop = pygame.Rect(px + MG_PANEL_W - 40 - bw, py + 380, bw, bh)
    return allow, drop


PANEL_RECT = Rect(*_ff_panel_rect(), MG_PANEL_W, MG_PANEL_H)
START = Rect(505, 490, 270, 52)
CLOSE = Rect(PANEL_RECT.right - 62, PANEL_RECT.y + 23, 38, 38)
TUTORIALS = {
    "cable_patch": (
        "Kabel verbinden",
        3,
        (
            "Ziehe die drei Stecker zu den passenden Buchsen rechts.",
            "Orientiere dich an der Farbe und dem Buchstaben am Kabel.",
            "Du hast 25 Sekunden. Eine falsche Buchse kostet ein Leben.",
        ),
    ),
    "frame_forwarder": (
        "Frames weiterleiten",
        MG_FF_GOAL,
        (
            "Auf dem fallenden Frame steht der Zielport A, B oder C.",
            "Lenke ihn mit ← und → oder klicke den passenden Port an.",
            "Sofort senden mit ↓, Leertaste oder erneutem Klick auf den Port.",
        ),
    ),
    "route_table": (
        "Routen wählen",
        MG_RT_GOAL,
        (
            "Lies die Zieladresse und wähle das passende Netz.",
            "10 am Anfang führt zu Route 1, 192.168 zu Route 2.",
            "Für alle anderen Adressen wählst du die Standardroute 3.",
        ),
    ),
    "packet_inspector": (
        "Pakete prüfen",
        MG_PI_GOAL,
        (
            "Vergleiche das Paket mit den Regeln von oben nach unten.",
            "Die erste passende Regel entscheidet. Sonst gilt DROP.",
            "Drücke A für ALLOW und D für DROP oder klicke deine Wahl an.",
        ),
    ),
    "dns_resolver": (
        "Namen auflösen",
        MG_DNS_GOAL,
        (
            "Lies den gesuchten Hostnamen und finde ihn in der Tabelle.",
            "Wähle die IP-Adresse, die in derselben Zeile steht.",
            "Antworte per Klick oder mit den Tasten 1 bis 4.",
        ),
    ),
    "load_balancer": (
        "Last verteilen",
        MG_LB_GOAL,
        (
            "Verteile jede Anfrage auf einen der drei Serverpools.",
            "Die Vorschau zeigt dir, wie voll der Pool danach wäre.",
            "Nimm den leersten Pool. Sind alle rot, warte kurz.",
        ),
    ),
}


TRAIN_BACK = Rect(898, 93, 159, 40)
TRAIN_CARDS = {
    uid: Rect(222 + i % 3 * 284, 206 + i // 3 * 206, 268, 188)
    for i, uid in enumerate(TIER_CHALLENGE)
}
RETRY = Rect(650, 492, 245, 50)
OVERVIEW = Rect(385, 492, 245, 50)


def race_time(ms):
    return f"{ms / 1000:.2f} s".replace(".", ",")


def draw_training(c, game):
    draw_city(c)
    _sheet(c, Rect(185, 59, 910, 602))
    c.icon("bolt", 29, CYAN_C, 239, 112)
    c.text("Minispiel-Training", 27, WHITE, 267, 112, bold=True)
    c.button(TRAIN_BACK, "Zurück", "back", size=15)
    c.text(
        "Übe ohne Einsatz. Dein Netzwerk pausiert, deine Bestzeiten bleiben gespeichert.",
        16,
        DIM,
        224,
        161,
        max_w=834,
    )
    for i, (uid, r) in enumerate(TRAIN_CARDS.items()):
        index, item = next((j, u) for j, u in enumerate(UPGRADES) if u["id"] == uid)
        hover = c.hover(r)
        best = game.training_best.get(uid)
        title = TUTORIALS[TIER_CHALLENGE[uid]][0]
        c.panel(r, (23, 54, 78) if hover else PANEL_HL, CYAN_C if hover else BORDER, 14)
        c.panel((r.x + 14, r.y + 14, 28, 28), BG, BORDER, 7)
        c.text(i + 1, 15, CYAN_C, r.x + 28, r.y + 28, "center", True)
        c.icon(
            "play" if hover else "check" if best else "chevron",
            20,
            CYAN_C if hover else GREEN_C if best else DIM,
            r.right - 26,
            r.y + 28,
        )
        c.light(r.centerx, r.y + 55, 74, (6, 48, 75) if hover else (5, 20, 41))
        c.image(index, 90 if c.motion and hover else 81, r.centerx, r.y + 54)
        c.text(item["name"], 13, CYAN_C, r.centerx, r.y + 106, "center", True)
        c.text(title, 18, WHITE, r.centerx, r.y + 131, "center", True, r.w - 18)
        c.text(
            "Bestzeit    " + race_time(best) if best else "Noch keine Bestzeit",
            13,
            GOLD if best else DIM,
            r.centerx,
            r.y + 162,
            "center",
            bool(best),
        )
    c.text(
        game.save_notice or "Wähle mit der Maus oder mit 1 bis 6.  Esc bringt dich zurück.",
        13,
        GOLD if game.save_notice else DIM,
        640,
        630,
        "center",
        max_w=830,
    )


def _header(c, mg, now, title, goal, icon):
    x, y = PANEL_RECT.topleft
    c.image(icon, 53, x + 55, y + 45)
    c.text(title, 23, WHITE, x + 96, y + 31, bold=True)
    total = sum(v["placed_port"] is not None for v in mg.get("cables", []))
    score = mg.get("score", total)
    for i in range(goal):
        c.panel((x + 96 + i * 18, y + 58, 14, 6), GREEN_C if i < score else (46, 68, 99), None, 3)
    c.text(f"{score} / {goal}", 14, WHITE, x + 101 + 18 * goal, y + 60, bold=True)
    if mg.get("practice"):
        c.text(race_time(mg["elapsed_ms"]), 14, CYAN_C, x + 449, y + 43, "midright", True, 86)
    c.text("Leben", 13, DIM, x + 469, y + 43, bold=True)
    for i in range(2 if mg["type"] == "cable_patch" else 3):
        c.text("♥", 21, RED_C if i < mg["lives"] else BORDER, x + 535 + i * 23, y + 43, "center")
    icon_button(c, CLOSE, "close")
    ratio = 1
    if "start_time" in mg:
        ratio = 1 - (now - mg["start_time"]) / MG_CP_TIME_MS
    elif mg.get("packet"):
        ratio = (mg["deadline"] - now) / mg["window_ms"]
    elif mg.get("packet_ip") or mg.get("query") or mg.get("request"):
        ratio = 1 - (now - mg["timer_start"]) / mg["timer_ms"]
    elif mg.get("frame"):
        ratio = 1 - mg["frame"]["y"] / (MG_FF_ARENA_H - MG_FF_FRAME_H)
    col = CYAN_C if ratio > 0.35 else GOLD if ratio > 0.15 else RED_C
    c.bar((x + 30, y + 88, 620, 6), ratio, col)


def _tutorial(c, item, icon, title, lines, goal, practice):
    icon_button(c, CLOSE, "close")
    c.light(640, 194, 115, (7, 37, 67))
    c.image(icon, 90, 640, 193)
    c.text(
        f"Training  ·  {item['name']}" if practice else f"{item['name']} freischalten",
        15,
        CYAN_C,
        640,
        259,
        "center",
        True,
    )
    c.text(title, 27, WHITE, 640, 295, "center", True)
    for i, line in enumerate(lines):
        c.text(line, 16, WHITE if not i else DIM, 640, 345 + i * 27, "center", max_w=619)
    rule = (
        "Hier verlierst du keine Pakete und schaltest keine Geräte frei."
        if practice
        else "Bei Niederlage oder Abbruch verlierst du 25 % deiner Pakete."
    )
    c.text(f"Ziel   {goal} Treffer     ·     {rule}", 13, GOLD, 640, 449, "center", max_w=628)
    c.button(START, "Los geht’s", "play", solid=True, size=17)
    c.text(
        "Esc für die Übersicht" if practice else "Zurück mit Esc   ·   Hier noch ohne Verlust",
        12,
        DIM,
        640,
        568,
        "center",
    )


def _result(c, mg, item, icon, now):
    won = mg["result"] == "won"
    f = min(1.0, (now - mg["result_at"]) / MG_RESULT_DELAY)
    col = GREEN_C if won else RED_C
    c.light(640, 283, 188, (4, 72, 61) if won else (67, 11, 24))
    if won and c.motion:
        for i in range(24):
            a = math.tau * i / 24 + f * 0.53
            reach = 53 + (145 + 22 * math.sin(13 * i)) * (1 - (1 - f) ** 4)
            x, y = 640 + reach * math.cos(a), 285 + 0.55 * reach * math.sin(a) + 72 * f * f
            c.panel((x, y, 5, 5), mix(GOLD if i % 2 else col, PANEL, f), None, 1)
    c.image(icon, 113, 640, 283, not won)
    if mg.get("practice"):
        title = (
            "Neue Bestzeit!"
            if mg.get("record")
            else "Training geschafft"
            if won
            else "Versuch beendet"
        )
        note = (
            f"{item['name']}   ·   {race_time(mg['elapsed_ms'])}"
            if won
            else "Du kannst sofort wieder üben."
        )
        c.text(title, 28, col, 640, 390, "center", True)
        c.text(note, 18, WHITE, 640, 436, "center", True)
        c.button(OVERVIEW, "Übersicht", "back", size=16)
        c.button(RETRY, "Noch mal  [Enter]", "play", solid=True, size=16)
        return
    title = f"{item['name']} freigeschaltet" if won else "Verbindung fehlgeschlagen"
    c.text(title, 28, col, 640, 390, "center", True, 600)
    desc = (
        "Du kannst das Gerät jetzt im Shop kaufen."
        if won
        else "25 % deiner Pakete verloren. Neuer Versuch in 15 Sekunden."
    )
    c.text(desc, 16, WHITE, 640, 436, "center")
    c.bar((480, 492, 320, 6), 1 - f, col)


def _cables(c, mg, x, y, now):
    seconds = max(0, math.ceil((mg["start_time"] + MG_CP_TIME_MS - now) / 1000))
    c.text("Anschluss", 13, DIM, x + 95, y + 119, "center", True)
    c.text(
        f"Noch {seconds} s", 15, GOLD if seconds < 8 else CYAN_C, x + 355, y + 119, "center", True
    )
    c.text("Buchse", 13, DIM, x + 555, y + 119, "center", True)
    for i, cable in enumerate(mg["cables"]):
        col = cable["color"]
        ax, ay = _cp_pc_pos(i)
        bx, by = _cp_port_pos(i)
        c.panel((ax - 47, ay - 23, 83, 46), BG, BORDER, 8)
        c.icon("hardware", 24, col, ax - 25, ay)
        c.text(chr(65 + i), 19, col, ax + 10, ay, "center", True)
        near = math.dist(c.mouse, (bx, by)) < 34 and mg["dragging_idx"] is not None
        c.panel(
            (bx - 32, by - 26, 65, 52),
            mix(BG, col, 0.23 if near else 0.08),
            WHITE if near else col,
            9,
            2,
        )
        c.text(chr(65 + i), 19, col, bx + 5, by, "center", True)
        c.panel((bx - 29, by - 12, 12, 24), BG, col, 3)
        if cable["placed_port"] is not None:
            c.icon("check", 23, GREEN_C, bx + 61, by)
    order = sorted(
        range(3), key=lambda i: (i == mg["dragging_idx"], mg["cables"][i]["placed_port"] is None)
    )
    # Die Stecker bleiben über allen Kreuzungen sichtbar und anklickbar.
    for i in order:
        cable = mg["cables"][i]
        col = cable["color"]
        start, end = _cp_anchor_pos(i), cable["end_pos"]
        if cable["placed_port"] is not None:
            waypoints = [(start[0] + 145, start[1] + 13), (end[0] - 88, end[1] + 8)]
        elif i == mg["dragging_idx"]:
            waypoints = [
                ((2 * start[0] + end[0]) / 3, start[1] + 26),
                ((start[0] + 2 * end[0]) / 3, end[1] + 22),
            ]
        else:
            waypoints = cable["waypoints"]
        path = _catmull_rom([start, *waypoints, end])
        c.path(BG, path, 12)
        c.path(mix(col, BG, 0.48), path, 8)
        c.path(col, path, 4)
        c.path(mix(col, WHITE, 0.6), path)
        if c.motion:
            p = path[int(((c.time * 0.61 + i * 0.25) % 1) * len(path))]
            c.circle(WHITE, *p, 2)
    for i in order:
        cable = mg["cables"][i]
        col = cable["color"]
        px, py = cable["end_pos"]
        ready = cable["placed_port"] is None
        selected = mg.get("keyboard_idx") == i
        hover = ready and (math.dist((px, py), c.mouse) < 22 or mg["dragging_idx"] == i or selected)
        if ready and mg["dragging_idx"] is None:
            c.panel(
                (px + 32, py - 13, 26, 26), col if selected else BG, col if selected else BORDER, 6
            )
            c.text(cable["slot_idx"] + 1, 13, INK if selected else DIM, px + 45, py, "center", True)
        if hover:
            c.light(px, py, 32, (30, 88, 121))
            c.pointer = True
        c.panel((px - 18, py - 15, 32, 30), col, WHITE if hover else BG, 6, 2)
        c.panel((px + 11, py - 9, 11, 18), DIM, BG, 3)
        c.text(chr(65 + i), 15, INK, px - 3, py, "center", True)
    selected = mg.get("keyboard_idx")
    hint = "Ziehe A zu A, B zu B und C zu C."
    if selected is not None:
        hint = f"Stecker {chr(65 + selected)} gewählt  ·  Drücke die passende Buchstabentaste."
    c.text(hint, 16, WHITE, 640, y + 412, "center", True)
    c.text(
        "Alternativ Stecker mit 1–3 wählen, dann Buchse mit A–C.", 14, DIM, 640, y + 442, "center"
    )


def _frames(c, mg, x, y, now):
    colors = (CYAN_C, GREEN_C, GOLD)
    frame = mg["frame"]
    for i, (port, r) in enumerate(_ff_drop_zones()):
        lane = Rect(r.x, y + 109, r.w, MG_FF_ARENA_H)
        col = colors[i]
        lit = frame and i == frame["col"]
        c.panel(lane, mix(BG, col, 0.09 if lit else 0.02), col if lit else BORDER, 10)
        for j in range(3):
            cy = lane.centery - 20 + 20 * j
            cx = lane.centerx
            c.path(
                mix(BORDER, col, 0.4) if lit else BORDER,
                [(cx - 7, cy - 4), (cx, cy + 3), (cx + 7, cy - 4)],
                2,
            )
        c.button(r, f"{i + 1}     Port {port}", color=col, solid=bool(lit), size=16)
    landing = mg.get("landing")
    if landing and 0 <= now - landing["at"] < 250:
        f = (now - landing["at"]) / 250
        cx = _ff_columns()[landing["col"]][3]
        end = y + 109 + MG_FF_ARENA_H - 22
        col = GREEN_C if landing["correct"] else RED_C
        if c.motion:
            start = y + 109 + min(landing["y"] + 22, MG_FF_ARENA_H - 22)
            c.line(mix(col, BG, f), (cx, start + f * (end - start)), (cx, end), 3)
            c.circle(mix(col, BG, f), cx, end, 9 + 15 * f, 2)
        c.icon("check" if landing["correct"] else "close", 21, col, cx, end)
    if frame:
        cx = round(_ff_columns()[frame["col"]][3])
        if "moved" in frame and c.motion:
            blend = max(0, min(1, (now - frame["moved"]) / 120))
            cx += round((_ff_columns()[frame["from"]][3] - cx) * (1 - blend) ** 3)
        cy = round(y + 109 + frame["y"] + MG_FF_FRAME_H / 2)
        col = colors[MG_FF_PORTS.index(frame["port"])]
        c.light(cx, cy, 57, (8, 39, 71))
        c.panel((cx - 49, cy - 22, 98, 44), col, WHITE, 10)
        c.icon("packet", 24, INK, cx - 20, cy)
        c.text(frame["port"], 23, INK, cx + 13, cy, "center", True)
    c.text(
        "← → oder 1–3 für die Spur   ·   ↓ oder Leertaste zum Senden",
        14,
        DIM,
        640,
        y + 454,
        "center",
    )


def _answer(c, mg, i, r, value, active=True):
    fb = mg.get("feedback")
    col = CYAN_C
    if fb and fb.get("correct") == i:
        col = GREEN_C
    elif fb and fb.get("clicked") == i:
        col = RED_C
    hover = c.hover(r, active)
    c.panel(
        r,
        mix(PANEL, col, 0.18 if hover or col != CYAN_C else 0.05),
        col if hover or col != CYAN_C else BORDER,
        9,
    )
    c.panel((r.x + 12, r.centery - 14, 28, 28), BG, BORDER, 7)
    c.text(i + 1, 15, col, r.x + 26, r.centery, "center", True)
    c.text(value, 16, WHITE, r.centerx + 18, r.centery, "center", True, r.w - 55)


def _feedback(c, mg, default, wrong="Falsche Antwort"):
    fb = mg.get("feedback")
    if not fb:
        c.text(default, 13, DIM, 640, PANEL_RECT.bottom - 20, "center")
        return
    correct = fb["type"] == "correct"
    msg = {"timeout": "Zeit abgelaufen", "overflow": "Pool überlastet", "correct": "Richtig"}.get(
        fb["type"], wrong
    )
    if "expected" in fb:
        idx = fb["matched_rule"]
        rule = "Standardregel" if idx == -1 else f"Regel {idx + 1}"
        msg += "   ·   " + rule + "   →   " + fb["expected"].upper()
    if "correct" in fb and not correct:
        msg += f"   ·   Lösung {fb['correct'] + 1}"
    c.text(msg, 15, GREEN_C if correct else RED_C, 640, PANEL_RECT.bottom - 20, "center", True)


def _routes(c, mg, x, y, now):
    c.text("Zieladresse", 16, DIM, 640, y + 143, "center")
    c.text(mg["packet_ip"] or mg.get("last_ip") or "…", 31, WHITE, 640, y + 187, "center", True)
    c.text("Welches Netz passt am besten?", 17, CYAN_C, 640, y + 250, "center", True)
    for i, (rect, route, hint) in enumerate(
        zip(_rt_route_rects(x, y), _rt_routes(), ("10.x.x.x", "192.168.x.x", "Alle anderen"))
    ):
        c.text(hint, 14, route["col"], rect.centerx, rect.y - 24, "center", True)
        _answer(c, mg, i, rect, route["label"], bool(mg["packet_ip"]))
    _feedback(c, mg, "Klick oder Tasten 1–3", "Falsche Route")


def _inspector(c, mg, x, y, now):
    pkt = mg["packet"] or mg.get("last_packet")
    fb = mg["feedback"]
    c.panel((x + 30, y + 115, 270, 240), BG, BORDER, 12)
    c.text("Eingangspaket", 16, CYAN_C, x + 48, y + 141, bold=True)
    for i, (key, name) in enumerate(
        (
            ("proto", "Protokoll"),
            ("src_ip", "Quelle"),
            ("dst_ip", "Ziel"),
            ("dst_port", "Zielport"),
            ("flags", "Flags"),
        )
    ):
        cy = y + 184 + i * 34
        value = (pkt.get(key) if pkt else None) or "–"
        c.text(name, 13, DIM, x + 48, cy)
        c.text(value, 15, WHITE, x + 283, cy, "midright", True, 160)
    c.text("Erste passende Regel", 16, CYAN_C, x + 325, y + 140, bold=True)
    for i, rule in enumerate(mg["rules"]):
        cy = y + 188 + i * 43
        if fb and fb["matched_rule"] == i:
            c.panel((x + 315, cy - 16, 343, 32), PANEL_HL, BORDER, 8)
        col = GREEN_C if rule["verdict"] == "allow" else RED_C
        c.text(i + 1, 13, DIM, x + 324, cy)
        c.text(rule["text"], 14, col, x + 348, cy, bold=True, max_w=300)
    c.text(
        "Keine passende Regel  →  DROP",
        14,
        WHITE if fb and fb["matched_rule"] == -1 else DIM,
        x + 323,
        y + 328,
        bold=True,
    )
    for r, label, col in zip(_pi_button_rects(x, y), ("A    ALLOW", "D    DROP"), (GREEN_C, RED_C)):
        c.button(r, label, color=col, solid=True, enabled=bool(mg["packet"]), size=17)
    _feedback(c, mg, "Erlauben oder verwerfen", "Falsche Entscheidung")


def _dns(c, mg, x, y, now):
    query = mg.get("query") or mg.get("last_query")
    c.text("Gesuchter Host", 14, DIM, x + 40, y + 136)
    c.text(query["name"] if query else "…", 20, WHITE, x + 173, y + 136, bold=True)
    c.panel((x + 30, y + 162, 620, 150), BG, BORDER, 10)
    if query:
        for i, z in enumerate(query["zone"]):
            cy = y + 185 + i * 34
            c.text(z["name"], 16, WHITE, x + 50, cy)
            c.icon("arrow", 18, DIM, 640, cy)
            c.text(z["ip"], 16, CYAN_C, x + 628, cy, "midright", True)
    for i, r in enumerate(_dns_option_rects(x, y)):
        _answer(c, mg, i, r, query["options"][i] if query else "…", bool(mg["query"]))
    _feedback(c, mg, "Klick oder Tasten 1–4", "Falsche IP")


def _pools(c, mg, x, y, now):
    req = mg["request"]
    weight = req["weight"] if req else 0
    total = [v + weight for v in mg["loads"]]
    waiting = min(total) > 100
    c.text(
        f"Neue Anfrage   +{math.ceil(weight)} %" if req else "…",
        21,
        WHITE,
        640,
        y + 132,
        "center",
        True,
    )
    for i, r in enumerate(_lb_pool_rects(x, y)):
        current = mg["loads"][i]
        nxt = total[i]
        col = RED_C if nxt > 100 else GREEN_C
        hover = c.hover(r, bool(req))
        c.panel(r, PANEL_HL if hover else BG, col if hover or nxt > 100 else BORDER, 11)
        c.text(f"Pool {i + 1}", 15, WHITE, r.centerx, r.y + 22, "center", True)
        c.panel((r.x + 26, r.y + 45, r.w - 52, 103), PANEL_HL, None, 7)
        for val, color in ((nxt, col), (current, BLUE_C)):
            high = round(min(100, val))
            if high:
                c.panel((r.x + 28, r.y + 146 - high, r.w - 56, high), color, None, 4)
        c.text(
            f"{math.ceil(current)} %   →   {math.ceil(nxt)} %",
            15,
            col if req else DIM,
            r.centerx,
            r.bottom - 25,
            "center",
            True,
        )
    c.text(
        "Warte kurz, bis wieder Platz ist."
        if waiting
        else "Bleib mit der neuen Anfrage bei höchstens 100 %.",
        15,
        GOLD if waiting else WHITE,
        640,
        y + 406,
        "center",
        True,
    )
    _feedback(c, mg, "Klick oder Tasten 1–3")


def draw(c, mg, now):
    _sheet(c, PANEL_RECT)
    kind = mg["type"]
    icon, item = next((i, u) for i, u in enumerate(UPGRADES) if u["id"] == mg["target"])
    title, goal, lines = TUTORIALS[kind]
    if mg.get("tutorial"):
        _tutorial(c, item, icon, title, lines, goal, mg.get("practice"))
    elif mg["result"]:
        _result(c, mg, item, icon, now)
    else:
        _header(c, mg, now, title, goal, icon)
        views = {
            "cable_patch": _cables,
            "frame_forwarder": _frames,
            "route_table": _routes,
            "dns_resolver": _dns,
            "packet_inspector": _inspector,
            "load_balancer": _pools,
        }
        views[kind](c, mg, *PANEL_RECT.topleft, now)


def option_rects(kind):
    x, y = PANEL_RECT.topleft
    if kind == "frame_forwarder":
        return [r for port, r in _ff_drop_zones()]
    return {
        "route_table": _rt_route_rects,
        "packet_inspector": _pi_button_rects,
        "dns_resolver": _dns_option_rects,
        "load_balancer": _lb_pool_rects,
    }[kind](x, y)
