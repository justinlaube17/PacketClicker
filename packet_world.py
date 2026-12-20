"""Animierte Karte, Paketplattform und Rückmeldungen im logischen Spielfeld."""

import json
import math
import random
from functools import lru_cache

import pygame

from packet_art import BG, CYAN_C, GOLD, GREEN_C, RED_C, WHITE, asset, bezier, gradient, mix
from packet_content import ASCENSION_MS

# Längengrad, Breitengrad, Ortsname, Versatz des Kürzels auf der Karte.
HUBS = {
    "SJC": (-122, 37, "San José", -15, 17),
    "ASH": (-77, 39, "Ashburn", 17, -16),
    "GRU": (-46, -23, "São Paulo", -24, 8),
    "LON": (0, 51, "London", -23, 12),
    "FRA": (9, 50, "Frankfurt", 22, -13),
    "JNB": (28, -26, "Johannesburg", 25, -1),
    "BOM": (73, 19, "Mumbai", 0, 18),
    "SIN": (104, 1, "Singapur", 0, 17),
    "TYO": (140, 36, "Tokio", 10, 17),
    "SYD": (151, -34, "Sydney", 23, 9),
}
LINKS = (
    ("SJC", "ASH", 43),
    ("ASH", "GRU", 23),
    ("FRA", "TYO", 56),
    ("SIN", "SYD", 25),
    ("LON", "FRA", 18),
    ("TYO", "SIN", 32),
    ("BOM", "SIN", 23),
    ("ASH", "LON", 47),
    ("FRA", "BOM", 29),
    ("FRA", "GRU", 43),
    ("FRA", "JNB", 44),
    ("SJC", "TYO", 87),
    ("ASH", "FRA", 64),
)
_VISUAL_RNG = random.Random()


def _project(x, y, w, h):
    # Die Projektion hält den Nordatlantik frei. Die Antarktis liegt außerhalb.
    return round(w * (0.50 + x / 365)), round(h * (0.612 - y / 118))


@lru_cache(maxsize=1)
def _land():
    with open(asset("assets/land.json"), encoding="utf-8") as file:
        return json.load(file)


@lru_cache(maxsize=1)
def world(w, h):
    """Ein teures Grundbild pro Auflösung. Der Spielstand ist kein Cache-Key."""
    img = gradient(w, h, (12, 31, 59), (6, 18, 40)).copy()
    step = max(4, round(w / 158))
    grid = round(w / 13)
    for x in range(w // 2 % grid, w, grid):
        pygame.draw.line(img, (18, 39, 67), (x, 0), (x, h))
    for y in range(h // 2 % grid, h, grid):
        pygame.draw.line(img, (18, 39, 67), (0, y), (w, y))
    for x in range(w // 2 % grid, w, grid):
        for y in range(h // 2 % grid, h, grid):
            pygame.draw.circle(img, (36, 61, 93), (x, y), 1)
    mask = pygame.Surface((w, h))
    outlines = []
    for landmass in _land():
        points = [_project(x, y, w, h) for x, y in landmass]
        pygame.draw.polygon(mask, "white", points)
        pygame.draw.polygon(img, (14, 42, 75), points)
        outlines.append(points)
    rng = random.Random(117)
    for y in range(step // 2, h, step):
        for x in range(step // 2, w, step):
            if mask.get_at((x, y)).r:
                v = rng.uniform(0.12, 0.87)
                color = mix((19, 53, 89), (32, 99, 150), v)
                pygame.draw.circle(img, color, (x, y), max(1, step // 4))
    for coast in outlines:
        pygame.draw.aalines(img, (34, 79, 120), True, coast)
    # Der dunkle Verlauf trennt Beschriftung und Küsten an den Rändern.
    for y in range(h):
        r = min(1.0, y / (h * 0.24), (h - y) / (h * 0.21))
        b = round(255 * (0.36 + 0.64 * r))
        img.fill((b, b, b), (0, y, w, 1), special_flags=pygame.BLEND_RGB_MULT)
    return img


def _link(positions, a, b, lift):
    start, end = positions[a], positions[b]
    x = (start[0] + end[0]) / 2
    if abs(end[0] - start[0]) < 90 and {a, b} != {"LON", "FRA"}:
        x += 38 if "FRA" in (a, b) else -29
    if {a, b} == {"FRA", "GRU"}:
        x -= 170
    elif {a, b} == {"FRA", "JNB"}:
        x += 131
    ctrl = x, (start[1] + end[1]) / 2 - lift
    return start, ctrl, end


@lru_cache(maxsize=32)
def _tail_palette(color):
    return [mix((20, 56, 89), color, 1 - i * 0.15) for i in range(6)]


def _streak(c, curve, t, color, bright):
    x, y = bezier(*curve, t)
    trail = _tail_palette(color)
    prev = x, y
    for i in range(1, 6):
        end = bezier(*curve, max(0, t - i * 0.009))
        c.line(trail[i], prev, end, 1.5 if bright else 1)
        prev = end
    c.light(x, y, 16 if bright else 11, (147, 84, 16) if bright else (10, 87, 136))
    c.circle(color, x, y, 3.2 if bright else 2)
    c.circle(WHITE, x, y, 1)


@lru_cache(maxsize=1)
def _network_layer(rect, scale, size, origin, destination, ready, tier):
    """Nur der Ausbau oder eine neue Route ändert das statische Leitungsnetz."""
    r = pygame.Rect(rect)
    layer = world(*size).copy()
    moving = []
    positions = {}
    for key, (lon, lat, _, _, _) in HUBS.items():
        x, y = _project(lon, lat, r.w, r.h)
        # Zwei dicht benachbarte Städte am oberen Rand der Plattform.
        if key == "LON":
            x -= 15
            y -= 3
        elif key == "FRA":
            x += 7
        elif key == "GRU":
            x -= 5
        positions[key] = r.x + x, r.y + y
    active = {origin, destination}
    route_color = GREEN_C if ready else GOLD
    # Die aktive Strecke wird zuletzt gezeichnet. Über den Pazifik läuft
    # dieselbe Kurve am gegenüberliegenden Kartenrand weiter.
    for i, (a, b, lift) in sorted(enumerate(LINKS), key=lambda pair: set(pair[1][:2]) == active):
        selected = {a, b} == active
        if selected and b == origin:
            a, b = b, a
        live = selected or i <= min(11, 4 + tier)
        if not live and i > 8:
            continue
        if {a, b} == {"SJC", "TYO"}:
            sx, sy = positions[a]
            ex, ey = positions[b]
            width = r.w if ex < sx else -r.w
            curve = ((sx, sy), ((sx + ex + width) / 2, (sy + ey) / 2 - 79), (ex + width, ey))
            curves = (curve, tuple((x - width, y) for x, y in curve))
        else:
            curves = (_link(positions, a, b, lift),)
        for curve in curves:
            points = [bezier(*curve, j / 36) for j in range(37)]
            line = [
                (round(px * scale) - round(r.x * scale), round(py * scale) - round(r.y * scale))
                for px, py in points
            ]
            if selected:
                pygame.draw.lines(
                    layer,
                    (34, 105, 96) if ready else (100, 79, 51),
                    False,
                    line,
                    max(1, round(3 * scale)),
                )
            color = route_color if selected else (47, 134, 184) if live else (38, 74, 113)
            pygame.draw.aalines(layer, color, False, line)
            if live:
                moving.append((i, curve, selected))
    return layer, positions, moving


def _ascend(c, center, positions, age):
    """Zum Bass bei 280 ms löst sich der Impuls vom Sockel und erreicht alle Knoten."""
    cx, cy = center
    for i, (x, y) in enumerate(positions.values()):
        elapsed = age - 280 - (i % 3) * 55
        travel = 250 + math.dist(center, (x, y)) * 1.25
        if 0 < elapsed < travel:
            arc = (cx + (x - cx) * 0.44, min(cy, y) - 42)
            _streak(c, (center, arc, (x, y)), elapsed / travel, GOLD, True)
        elif travel <= elapsed < travel + 400:
            p = (elapsed - travel) / 400
            c.circle(mix(GOLD, (17, 47, 74), p), x, y, 7 + 25 * p, 2)
            c.light(x, y, 28, (90, 45, 7))
    for burst in (280, 530):
        p = (age - burst) / 870
        if 0 < p < 1:
            for i in range(32):
                a = math.tau * (i / 32 + burst / 2100)
                radius = 72 + (185 + 41 * (i % 3)) * (1 - (1 - p) ** 2)
                dx, dy = math.cos(a), math.sin(a) * 0.59
                tx, ty = cx + radius * dx, cy + radius * dy + 61 * p**2
                col = mix(WHITE if i % 4 == 0 else GOLD, BG, p**1.65)
                c.line(col, (tx, ty), (tx + 14 * (1 - p) * dx, ty + 14 * (1 - p) * dy), 2)


def draw_network(c, r, contract, tier, delivery_ms=0, ascension_ms=0):
    layer, positions, moving = _network_layer(
        tuple(r),
        c.scale,
        c.rect(r).size,
        contract.origin,
        contract.destination,
        contract.ready,
        tier,
    )
    c.clip(r)
    c.screen.blit(layer, c.xy(r.topleft))
    route_color = GREEN_C if contract.ready else GOLD
    active = {contract.origin, contract.destination}
    for i, curve, selected in moving:
        for j in range(2 if selected or tier >= 7 else 1):
            u = (c.time * (0.46 if selected else 0.14 + i * 0.013) + i * 0.21 + j * 0.5) % 1
            _streak(c, curve, u, route_color if selected else CYAN_C, selected)
    if c.motion and ascension_ms:
        _ascend(c, r.center, positions, ASCENSION_MS - ascension_ms)
    for i, (key, (x, y)) in enumerate(positions.items()):
        selected = key in active
        col = route_color if selected else CYAN_C
        if selected:
            f = (c.time * 0.82 + i * 0.22) % 1
            c.circle(mix(col, (15, 36, 61), 0.3 + 0.7 * f), x, y, 8 + 11 * f, 1)
            c.light(x, y, 26, (96, 63, 11) if not contract.ready else (9, 109, 66))
        else:
            c.light(x, y, 17, (3, 67, 117))
        c.circle(BG, x, y, 6 if selected else 4)
        c.circle(col, x, y, 4.5 if selected else 3.3)
        c.circle(WHITE, x, y, 1.8 if selected else 1.2)
        dx, dy = HUBS[key][-2:]
        c.text(
            key,
            11 if selected else 10,
            col if selected else (151, 204, 238),
            x + dx,
            y + dy,
            "center",
            True,
            shadow=True,
        )
    if c.motion and delivery_ms:
        # Der Endpunkt der Lieferung ist der Start der nächsten Etappe.
        x, y = positions[contract.origin]
        u = 1 - delivery_ms / 850
        v = min(1.0, u * 1.6)
        c.circle(mix(GREEN_C, (13, 43, 71), v), x, y, 13 + 31 * v, 2)
        curve = ((x, y), ((x + r.centerx) / 2, min(y, r.centery) - 32), r.center)
        for i in range(3):
            p = (u - 0.068 * i) * 1.5
            if 0 < p < 1:
                sx, sy = bezier(*curve, p)
                c.light(sx, sy, 19, (3, 101, 69))
                c.image("packet", 26 - 4 * i, sx, sy)
    c.clip()


@lru_cache(maxsize=6)
def platform(width, boost):
    """Uplink mit drei beleuchteten Ringen und eingelassenen Kontakten."""
    w, h = 2 * width, round(width * 0.44)
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    energy = GOLD if boost else CYAN_C
    for i, (scale, offset, color) in enumerate(
        (
            (0.99, 0.15, (5, 9, 22)),
            (0.99, 0.055, (26, 64, 106)),
            (0.98, 0.04, (13, 24, 46)),
            (0.91, 0.03, (34, 74, 118)),
            (0.89, 0.02, (7, 22, 44)),
            (0.80, 0.01, (28, 59, 96)),
            (0.77, 0, (6, 18, 37)),
            (0.72, 0, mix(energy, BG, 0.59)),
            (0.69, 0, (4, 31, 56)),
            (0.49, 0, energy),
            (0.45, 0, mix((21, 94, 156), energy, 0.20)),
        )
    ):
        r = pygame.Rect(0, 0, round(w * scale), round(h * scale * 0.72))
        r.center = (w // 2, round(h * (0.42 + offset)))
        pygame.draw.ellipse(out, color, r)
        if i in (0, 4, 6):
            for j in range(18):
                if i == 0 and j % 3:
                    continue
                a = j * math.tau / 18
                col = GOLD if i == 0 else energy if i == 4 else (73, 128, 178)
                pygame.draw.arc(out, col, r, a + 0.07, a + 0.25, max(2, w // 125))
    return pygame.transform.smoothscale(out, (width, h // 2))


def draw_packet(c, game, center, radius, hover):
    """Der Würfel schwebt über einem festen Sockel. Impulse laufen unabhängig."""
    cx, cy = center
    t = c.time
    boost = game.click_buff_remaining > 0 or bool(game.ascension_ms)
    pulse = game.click_pulse if c.motion else 0
    accent = GOLD if boost else CYAN_C
    c.light(cx, cy, 195, (19, 55, 90) if not boost else (90, 59, 16))
    py = cy + radius - 4
    c.center(platform(c.unit(222), boost), cx, py)
    c.light(cx, py - 5, 89, (5, 79, 112) if not boost else (118, 66, 8))
    # Für jeden ausgebauten Gerätetyp leuchtet ein Kontakt am vorderen Rand.
    ports = sum(count > 0 for count in game.owned.values())
    for i in range(15):
        dx = (i - 7) * 10
        y = py + 18 - (dx / 31) ** 2
        col = (GOLD if boost else GREEN_C) if i < ports else (28, 54, 80)
        c.panel((cx + dx - 4, y - 1, 8, 3), col, None, 1)
        if i < ports:
            c.light(cx + dx, y, 7, (69, 39, 6) if boost else (4, 65, 41))
    # Die Lauflichter bleiben am Sockel, während der Würfel schwebt.
    for i in range(4):
        a = t * 0.95 + i * math.tau / 4
        x, y = cx + math.cos(a) * 96, py - 4 + math.sin(a) * 16
        c.light(x, y, 11, (24, 97, 134))
        c.circle(WHITE, x, y, 1.6)
    for i in range(15 + min(ports, 15)):
        u = (t * (0.24 + i * 0.007) + i * 0.619) % 1
        x = cx + (38 + (i * 37 % 82)) * (1 if i % 2 else -1) + 10 * math.sin(4 * u + i)
        y = py - u * (144 + (i % 6) * 12)
        size = 1 + i % 3
        c.panel((x, y, size, size), mix((14, 38, 77), accent, math.sin(math.pi * u)), None, 0)
    for dx in (-30, -12, 0, 12, 30):
        c.line(mix(accent, (14, 70, 113), 0.44), (cx + dx, py - 4), (cx + dx, py - 57), 2)
    # Einzelne Einschläge folgen einer Ausbreitungswelle mit Funken.
    if c.motion:
        for i, sw in enumerate(game.click_shockwaves[-4:]):
            f = min(sw["age"] / sw["ttl"], 1.0)
            col = mix(sw["col"], (20, 58, 95), f**0.65)
            reach = 86 + 85 * (1 - (1 - f) ** 3)
            if f < 0.65:
                for j in range(8):
                    ang = j * math.tau / 8 + 0.23 * i + f * 0.53
                    x, y = math.cos(ang), math.sin(ang)
                    c.line(
                        col,
                        (cx + x * reach, cy + y * reach * 0.81),
                        (cx + x * (reach + 14 * (1 - f)), cy + y * (reach + 14 * (1 - f)) * 0.81),
                        2,
                    )
            else:
                continue
            if i == len(game.click_shockwaves[-4:]) - 1:
                c.circle(col, cx, cy, reach * 0.83, 1)
    if c.motion and 0 < game.delivery_ms <= 490:
        u = 1 - game.delivery_ms / 490
        r = 76 + 64 * (1 - (1 - u) ** 2)
        for i in range(16):
            a = math.tau * i / 16 + u * 0.22
            x, y = cx + r * math.cos(a), cy + 0.76 * r * math.sin(a)
            c.panel((x - 2, y - 2, 4, 4), mix(GREEN_C if i % 2 else GOLD, BG, u * u), None, 1)
    # Kurzer mechanischer Hub beim Klicken, danach langsames Schweben.
    displacement = (math.sin(t * 2.35) * 4 if c.motion else 0) + pulse * pulse * 12
    if c.motion and game.ascension_ms:
        age = ASCENSION_MS - game.ascension_ms
        if age <= 280:
            displacement += 14 * (age / 280) ** 2
        else:
            # Ausfedern ohne den Würfel oder seine Trefferzone zu verzerren.
            displacement += 14 * math.cos((age - 280) / 82) * math.exp(-(age - 280) / 350)
    size = 179 + (8 if hover and c.motion else 0) - round(pulse * pulse * 16)
    if hover or pulse > 0:
        c.light(cx, cy, 152, (8, 70, 110))
    c.image("packet", size, cx, cy - 15 + displacement)


class FloatingText:
    """Vier abwechselnde Bahnen neben dem Würfel, auch bei schnellen Klicks."""

    def __init__(self, center, lane, msg, col):
        self.center = center
        self.lane = lane
        self.msg, self.col = msg, col
        self.age = 0
        self.ttl = 740

    def update(self, dt):
        self.age += dt

    def draw(self, c):
        f = min(1, self.age / self.ttl)
        if not c.motion and f > 0.48:
            return
        rise = (1 - (1 - f) ** 2) if c.motion else 0
        direction = 1 if self.lane % 2 == 0 else -1
        x = self.center[0] + direction * (96 + 27 * rise)
        y = self.center[1] - 25 + self.lane // 2 * 73 - 45 * rise
        c.text(
            self.msg,
            22,
            self.col,
            x,
            y,
            "midleft" if direction > 0 else "midright",
            True,
            160,
            round(255 * (1 - f**3)),
            outline=True,
        )

    @property
    def done(self):
        return self.age >= self.ttl


class NetPacket:
    """Beim Klick leuchtet die Verbindung zu einem aktiven Gerät auf."""

    def __init__(self, sx, sy, tx, ty, col=CYAN_C):
        self.curve = ((sx, sy), ((sx + tx) / 2, (sy + ty) / 2 - 95), (tx, ty))
        self.col = col
        self.prog = 0.0

    def update(self, dt):
        self.prog = min(1, self.prog + dt / 510)

    def draw(self, c):
        if c.motion:
            _streak(c, self.curve, self.prog, self.col, False)

    @property
    def done(self):
        return self.prog >= 1


class DDoSPacket:
    """Störpakete bleiben auf der Karte, überdecken also keine Kaufknöpfe."""

    @classmethod
    def spawn(cls, rect, active=(), reduced=False):
        # Feste Spuren halten Nummern stabil und lassen die Mitte für den Würfel frei.
        used = {pkt.key for pkt in active}
        available = [key for key in range(1, 7) if key not in used]
        if not available:
            return None
        key = _VISUAL_RNG.choice(available)
        side, lane = divmod(key - 1, 3)
        x = rect.left + 50 + lane * 65 if not side else rect.right - 180 + lane * 65
        y = rect.top + 77
        lifetime = _VISUAL_RNG.uniform(1850, 2850)
        if reduced:
            y += 84 + 50 * lane
        return cls(key, x, y, (rect.bottom - 19 - y) if not reduced else 0, lifetime)

    def __init__(self, key, x, y, distance, lifetime):
        self.key = key
        self.x0 = self.x = x
        self.y0 = self.y = y
        self.distance = distance
        self.age = 0
        self.lifetime = lifetime
        self.radius = 16

    def update(self, dt):
        self.age += dt
        if self.distance:
            progress = self.age / self.lifetime
            self.y = self.y0 + self.distance * progress
            self.x = self.x0 + 10 * math.sin(progress * math.tau + self.key)

    def hit(self, pos):
        return math.dist(pos, (self.x, self.y)) <= self.radius + 5

    def draw(self, c):
        hover = c.enabled and self.hit(c.mouse)
        c.pointer |= hover
        c.light(self.x, self.y, 37, (143, 18, 33))
        c.circle(RED_C if hover else (89, 15, 41), self.x, self.y, self.radius)
        c.circle(WHITE if hover else RED_C, self.x, self.y, self.radius, 2)
        c.text(str(self.key), 16, WHITE, self.x, self.y, "center", True)

    @property
    def done(self):
        return self.age >= self.lifetime
