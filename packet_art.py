"""Zeichenwerkzeuge für Packet Clicker. Alle Positionen sind logische Pixel.

Text, Icons, Linien und Sprites werden direkt in der Zielauflösung gezeichnet.
Der Mauszeiger benutzt die exakt inverse Transformation, auch bei Balken.
"""

import math
import os
import sys
from functools import lru_cache

import pygame

WIDTH, HEIGHT = 1280, 720
BG = (6, 13, 30)
PANEL = (14, 26, 48)
PANEL_HL = (23, 42, 71)
BORDER = (37, 59, 90)
WHITE = (239, 248, 255)
DIM = (158, 181, 211)
INK_MUTE = (117, 142, 175)
CYAN_C = (71, 223, 255)
BLUE_C = (102, 160, 255)
GREEN_C = (62, 235, 187)
GOLD = (255, 201, 98)
RED_C = (255, 111, 130)
ORANGE_C = (255, 157, 85)
PURPLE_C = (158, 139, 255)
RFC_COL = (201, 157, 255)
INK = (5, 23, 44)


def asset(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def mix(a, b, t):
    t = max(0, min(1, t))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


@lru_cache(maxsize=48)
def font(pixels, bold=False):
    return pygame.font.Font(asset("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), pixels)


@lru_cache(maxsize=512)
def lettering(value, pixels, bold, color):
    return font(pixels, bold).render(value, True, color)


@lru_cache(maxsize=96)
def outlined(value, pixels, bold, color, width):
    """Fester Rand, der auf hellen Kartenpunkten lesbar bleibt und mit ausblendet."""
    ink = lettering(value, pixels, bold, color)
    edge = lettering(value, pixels, bold, BG)
    out = pygame.Surface(
        (ink.get_width() + 2 * width, ink.get_height() + 2 * width), pygame.SRCALPHA
    )
    for dx in (0, width, width * 2):
        for dy in (0, width, width * 2):
            out.blit(edge, (dx, dy))
    out.blit(ink, (width, width))
    return out


@lru_cache(maxsize=3)
def _source(name):
    raw = pygame.image.load(asset("assets/" + name + ".png"))
    return raw.convert() if name == "backbone" else raw.convert_alpha()


@lru_cache(maxsize=24)
def _cut(index):
    """Trennlinien in der transparenten Fuge der 4×4-Sprite-Tafel."""
    if index == "packet":
        tile = _source(index)
    else:
        sheet = _source("hardware")
        x, y = index % 4, index // 4
        xs = (0, 305, 631, 945, sheet.get_width())
        ys = (0, 309, 632, 947, sheet.get_height())
        tile = sheet.subsurface(xs[x], ys[y], xs[x + 1] - xs[x], ys[y + 1] - ys[y])
    return tile.subsurface(tile.get_bounding_rect(min_alpha=96))


@lru_cache(maxsize=96)
def sprite(index, size, dim=False):
    image = _cut(index)
    target = image.get_rect().fit(pygame.Rect(0, 0, size, size))
    out = pygame.transform.smoothscale(image, target.size)
    if dim:
        out.fill((154, 174, 202, 214), special_flags=pygame.BLEND_RGBA_MULT)
    return out


@lru_cache(maxsize=1)
def city(w, h):
    return pygame.transform.smoothscale(_source("backbone"), (w, h))


@lru_cache(maxsize=48)
def aura(radius, color):
    # Gaußähnlicher Lichtfleck als additive Textur, unabhängig vom Untergrund.
    img = pygame.Surface((2 * radius, 2 * radius))
    for r in range(radius, 0, -1):
        a = (1 - (r / radius) ** 1.4) ** 3
        pygame.draw.circle(img, tuple(round(v * a) for v in color), (radius, radius), r)
    return img


@lru_cache(maxsize=48)
def gradient(w, h, top, bottom, radius=0):
    img = pygame.Surface((w, h), pygame.SRCALPHA if radius else 0)
    for y in range(h):
        img.fill(mix(top, bottom, y / max(1, h - 1)), (0, y, w, 1))
    if radius:
        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(mask, "white", mask.get_rect(), border_radius=radius)
        img.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return img


@lru_cache(maxsize=160)
def symbol(key, pixels, color):
    """Kleine eigene Vektorzeichen, unabhängig von Emoji- und Systemfonts."""
    k = 4
    img = pygame.Surface((24 * k, 24 * k), pygame.SRCALPHA)

    def line(*points, thick=2):
        pts = [(round(x * k), round(y * k)) for x, y in points]
        pygame.draw.lines(img, color, False, pts, round(k * thick))
        for p in pts:
            pygame.draw.circle(img, color, p, round(k * thick / 2))

    def ring(x, y, r, width=2):
        pygame.draw.circle(img, color, (x * k, y * k), round(r * k), round(width * k))

    def box(x, y, w, h, radius=2, width=2):
        pygame.draw.rect(img, color, (x * k, y * k, w * k, h * k), width * k, radius * k)

    def shape(*points):
        pygame.draw.polygon(img, color, [(x * k, y * k) for x, y in points])

    if key == "play":
        shape((5, 2), (21, 12), (5, 22))
    elif key == "chevron":
        line((9, 5), (16, 12), (9, 19), thick=2.4)
    elif key in ("arrow", "back"):
        d = 1 if key == "arrow" else -1
        line((3, 12), (21, 12))
        line((12 + 2 * d, 5), (12 + 9 * d, 12), (12 + 2 * d, 19))
    elif key == "check":
        line((3, 12), (9, 18), (21, 5), thick=2.6)
    elif key == "close":
        line((5, 5), (19, 19))
        line((5, 19), (19, 5))
    elif key == "lock":
        box(4, 10, 16, 12, 3)
        box(7, 2, 10, 10, 5)
        line((12, 15), (12, 17))
    elif key == "menu":
        for y in (5, 12, 19):
            line((3, y), (21, y))
    elif key == "music":
        line((8, 17), (8, 5), (20, 2), (20, 14))
        line((8, 8), (20, 5))
        for x, y in [(5, 18), (17, 15)]:
            ring(x, y, 4, 0)
    elif key == "sound":
        shape((1, 8), (6, 8), (12, 3), (12, 21), (6, 16), (1, 16))
        for r in (7, 11):
            pygame.draw.arc(
                img, color, ((11 - r) * k, (12 - r) * k, 2 * r * k, 2 * r * k), -0.83, 0.83, 2 * k
            )
    elif key == "settings":
        ring(12, 12, 8)
        ring(12, 12, 3.5)
        for i in range(8):
            dx, dy = math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)
            line((12 + 8 * dx, 12 + 8 * dy), (12 + 10 * dx, 12 + 10 * dy), thick=3)
    elif key == "exit":
        line((12, 2), (12, 11), thick=2.4)
        pygame.draw.arc(img, color, (3 * k, 3 * k, 18 * k, 19 * k), 2.12, 7.30, 2 * k)
    elif key == "stats":
        for i, y in enumerate((13, 4, 9)):
            box(2 + 7 * i, y, 5, 22 - y, 1, 0)
    elif key == "pulse":
        line((1, 12), (6, 12), (9, 3), (14, 21), (17, 12), (23, 12))
    elif key == "cursor":
        shape((3, 2), (21, 11), (14, 13), (20, 20), (17, 22), (11, 15), (7, 21))
    elif key == "packet":
        line((2, 7), (12, 2), (22, 7), (22, 17), (12, 22), (2, 17), (2, 7), (12, 12), (22, 7))
        line((12, 12), (12, 22))
    elif key == "hardware":
        for y in (3, 13):
            box(2, y, 20, 8, 2)
            line((6, y + 4), (7, y + 4))
    elif key == "research":
        line((8, 2), (16, 2))
        line((9, 2), (9, 9), (3, 19), (4, 21), (20, 21), (21, 19), (15, 9), (15, 2))
        line((7, 14), (17, 14))
    elif key == "rfc":
        line((4, 21), (4, 3), (20, 3), (20, 21), (4, 21))
        for y in (8, 12, 16):
            line((8, y), (16 if y != 16 else 13, y))
    elif key == "route":
        ring(5, 18, 4)
        ring(19, 5, 4)
        line((9, 18), (19, 18), (21, 16), (19, 12), (5, 12), (3, 9), (5, 5), (15, 5))
    elif key == "prestige":
        for y in (3, 11):
            line((3, y + 7), (12, y), (21, y + 7), thick=3)
    elif key == "trophy":
        line((6, 3), (18, 3), (18, 9), (16, 14), (12, 16), (8, 14), (6, 9), (6, 3))
        line((6, 5), (2, 5), (2, 8), (4, 11), (6, 11))
        line((18, 5), (22, 5), (22, 8), (20, 11), (18, 11))
        line((12, 16), (12, 21))
        line((7, 21), (17, 21))
    elif key == "terminal":
        line((3, 5), (10, 12), (3, 19))
        line((12, 19), (21, 19))
    elif key == "clock":
        ring(12, 12, 11)
        line((12, 6), (12, 12), (16, 14))
    elif key == "bolt":
        shape((14, 0), (3, 14), (11, 14), (9, 24), (21, 9), (13, 9))
    elif key == "help":
        ring(12, 12, 11)
        line((9, 9), (10, 7), (13, 7), (15, 9), (15, 11), (12, 13), (12, 14))
        ring(12, 17, 1.3, 0)
    elif key == "alert":
        line((12, 2), (1.5, 21), (22.5, 21), (12, 2))
        line((12, 9), (12, 13))
        ring(12, 17, 1.2, 0)
    elif key == "globe":
        ring(12, 12, 11)
        pygame.draw.ellipse(img, color, (7 * k, k, 10 * k, 22 * k), 2 * k)
        line((2, 12), (22, 12))
    else:
        raise ValueError(f"Unbekanntes Symbol {key}")
    return pygame.transform.smoothscale(img, (pixels, pixels))


class Canvas:
    def __init__(self, screen):
        self.screen = screen
        self.scale = screen.get_width() / WIDTH
        self.mouse = (-1, -1)
        self.pointer = False
        self.enabled = True
        self.time = 0.0
        self.motion = True
        self._backdrop_key = self._backdrop = None

    def unit(self, n):
        return round(n * self.scale)

    def xy(self, pos):
        return self.unit(pos[0]), self.unit(pos[1])

    def rect(self, r):
        x, y, w, h = r
        a, b = self.xy((x, y))
        return pygame.Rect(a, b, self.unit(x + w) - a, self.unit(y + h) - b)

    def logical(self, pos):
        x, y = self.screen.get_abs_offset()

        # Der linke Pixel einer gerundeten Kante gehört schon zur neuen
        # Schaltfläche. Ganzzahlige Division allein liegt teils 1 Pixel daneben.
        def axis(v):
            a = math.floor(v / self.scale)
            while self.unit(a + 1) <= v:
                a += 1
            return a

        return axis(pos[0] - x), axis(pos[1] - y)

    def begin(self, dt, reduced, mouse=None):
        self.mouse = self.logical(mouse if mouse is not None else pygame.mouse.get_pos())
        self.pointer = False
        self.enabled = True
        self.motion = not reduced
        if self.motion:
            self.time += min(dt, 75) / 1000

    def hover(self, rect, clickable=True):
        if self.enabled and rect.collidepoint(self.mouse):
            self.pointer |= clickable
            return True
        return False

    def clip(self, rect=None):
        self.screen.set_clip(self.rect(rect) if rect else None)

    def center(self, image, x, y, flags=0):
        self.screen.blit(image, image.get_rect(center=self.xy((x, y))), special_flags=flags)

    def image(self, key, size, x, y, dim=False):
        self.center(sprite(key, self.unit(size), dim), x, y)

    def icon(self, key, size, color, x, y):
        self.center(symbol(key, self.unit(size), color), x, y)

    def text(
        self,
        value,
        size,
        color,
        x,
        y,
        anchor="midleft",
        bold=False,
        max_w=None,
        alpha=255,
        shadow=False,
        outline=False,
    ):
        value = str(value)
        px = self.unit(size)
        if max_w is not None:
            limit = self.unit(max_w)
            while px > self.unit(10) and font(px, bold).size(value)[0] > limit:
                px -= 1
            if font(px, bold).size(value)[0] > limit:
                while value and font(px, bold).size(value + "…")[0] > limit:
                    value = value[:-1]
                value += "…"
        img = (
            outlined(value, px, bold, color, self.unit(2))
            if outline
            else lettering(value, px, bold, color)
        )
        rect = img.get_rect(**{anchor: self.xy((x, y))})
        if shadow:
            self.screen.blit(lettering(value, px, bold, BG), rect.move(0, self.unit(2)))
        if alpha != 255:
            img = img.copy()
            img.set_alpha(alpha)
        self.screen.blit(img, rect)

    def line(self, color, start, end, width=1):
        pygame.draw.line(self.screen, color, self.xy(start), self.xy(end), max(1, self.unit(width)))

    def path(self, color, points, width=1):
        pts = [self.xy(p) for p in points]
        if width == 1:
            pygame.draw.aalines(self.screen, color, False, pts)
        else:
            pygame.draw.lines(self.screen, color, False, pts, self.unit(width))

    def circle(self, color, x, y, radius, width=0):
        pygame.draw.circle(
            self.screen, color, self.xy((x, y)), max(1, self.unit(radius)), self.unit(width)
        )

    def light(self, x, y, radius, color):
        self.center(aura(self.unit(radius), color), x, y, pygame.BLEND_RGB_ADD)

    def panel(self, rect, fill=PANEL, border=BORDER, radius=12, width=1):
        r = self.rect(rect)
        rad = self.unit(radius)
        if fill:
            pygame.draw.rect(self.screen, fill, r, border_radius=rad)
        if border:
            pygame.draw.rect(self.screen, border, r, max(1, self.unit(width)), rad)

    def fade(self, rect, top, bottom, radius=0):
        r = self.rect(rect)
        self.screen.blit(gradient(r.w, r.h, top, bottom, self.unit(radius)), r)

    def reuse_backdrop(self, key):
        """Das gedimmte Bild bleibt bis zum nächsten Schlüsselwechsel stehen."""
        if key is not None and key == self._backdrop_key and self._backdrop is not None:
            return True
        self._backdrop_key, self._backdrop = key, None
        return False

    def dim(self, alpha=175):
        self.enabled = True
        self.pointer = False
        if self._backdrop is not None:
            self.screen.blit(self._backdrop, (0, 0))
        else:
            self.screen.blit(_veil(self.screen.get_size(), alpha), (0, 0))
            if self._backdrop_key is not None:
                self._backdrop = self.screen.copy()

    def bar(self, rect, fraction, color=CYAN_C, track=(30, 51, 79)):
        r = pygame.Rect(rect)
        self.panel(r, track, None, r.h // 2)
        if fraction > 0:
            r.w = max(2, round(r.w * min(fraction, 1)))
            self.panel(r, color, None, r.h // 2)

    def button(
        self,
        rect,
        label,
        icon=None,
        color=CYAN_C,
        *,
        solid=False,
        size=14,
        enabled=True,
        radius=9,
        align_left=False,
    ):
        r = pygame.Rect(rect)
        hover = self.hover(r, enabled) and enabled
        pressed = hover and pygame.mouse.get_pressed()[0]
        if solid and enabled:
            self.panel(r.move(0, 3), mix(color, BG, 0.54), None, radius)
            if pressed:
                r.y += 2
            self.fade(
                r,
                mix(color, WHITE, 0.38 if hover else 0.20),
                mix(color, (0, 129, 210), 0.04 if hover else 0.21),
                radius,
            )
            self.panel(r, None, mix(color, WHITE, 0.50), radius)
            ink = ic = INK
        else:
            self.panel(
                r,
                mix(PANEL, color, 0.18 if hover else 0.045) if enabled else (19, 32, 54),
                color if hover else BORDER,
                radius,
            )
            ink = WHITE if enabled else INK_MUTE
            ic = color if enabled else INK_MUTE
        left = r.x + 19 if align_left else r.centerx
        if icon:
            label_w = min(r.w - size - 24, font(self.unit(size), True).size(label)[0] / self.scale)
            offset = 0 if align_left else label_w / 2
            self.icon(icon, size + 4, ic, left + (9 if align_left else -offset - 6), r.centery)
            left += 36 if align_left else (size + 14) / 2
        self.text(
            label,
            size,
            ink,
            left,
            r.centery,
            "midleft" if align_left else "center",
            True,
            r.w - (64 if align_left and icon else size + 24 if icon else 10),
        )
        return hover


@lru_cache(maxsize=3)
def _veil(size, alpha):
    out = pygame.Surface(size)
    out.fill((2, 6, 17))
    out.set_alpha(alpha)
    return out


# Eigener Schriftzug in einem 10×12-Raster. Die zweite Kontur stanzt das
# Innere einer Glyphe aus. Es werden nur die Buchstaben des Logos benötigt.
_LETTERS = {
    "P": (
        ((0, 12), (0, 0), (8, 0), (10, 2), (10, 6), (8, 8), (3, 8), (3, 12)),
        ((3, 2.7), (6.5, 2.7), (7, 3.2), (7, 4.8), (6.5, 5.3), (3, 5.3)),
    ),
    "A": (
        ((0, 12), (0, 3), (3, 0), (10, 0), (10, 12), (7, 12), (7, 8.7), (3, 8.7), (3, 12)),
        ((3, 6), (3, 3.9), (4.2, 2.7), (7, 2.7), (7, 6)),
    ),
    "C": (
        (
            (10, 0),
            (10, 2.8),
            (4, 2.8),
            (3, 3.8),
            (3, 8.2),
            (4, 9.2),
            (10, 9.2),
            (10, 12),
            (2.5, 12),
            (0, 9.5),
            (0, 2.5),
            (2.5, 0),
        ),
    ),
    "K": (
        (
            (0, 0),
            (3, 0),
            (3, 4.6),
            (4.2, 4.6),
            (7, 0),
            (10.5, 0),
            (6.6, 5.9),
            (10.5, 12),
            (6.8, 12),
            (4.1, 7.3),
            (3, 7.3),
            (3, 12),
            (0, 12),
        ),
    ),
    "E": (
        (
            (0, 0),
            (10, 0),
            (10, 2.7),
            (3, 2.7),
            (3, 4.7),
            (9, 4.7),
            (9, 7.3),
            (3, 7.3),
            (3, 9.3),
            (10, 9.3),
            (10, 12),
            (0, 12),
        ),
    ),
    "T": (((0, 0), (10, 0), (10, 2.9), (6.5, 2.9), (6.5, 12), (3.5, 12), (3.5, 2.9), (0, 2.9)),),
    "L": (((0, 0), (3, 0), (3, 9.2), (10, 9.2), (10, 12), (0, 12)),),
    "I": (((0, 0), (3.4, 0), (3.4, 12), (0, 12)),),
    "R": (
        (
            (0, 12),
            (0, 0),
            (8, 0),
            (10, 2),
            (10, 6),
            (8, 8),
            (10.5, 12),
            (6.9, 12),
            (4.8, 8),
            (3, 8),
            (3, 12),
        ),
        ((3, 2.7), (6.5, 2.7), (7, 3.2), (7, 4.8), (6.5, 5.3), (3, 5.3)),
    ),
}


@lru_cache(maxsize=12)
def wordmark(word, width, height, blue=True):
    """Farbverlauf und Unterschneidung bleiben auch bei kleiner Darstellung scharf."""
    k = 4
    w, h = width * k, height * k
    total = sum(4.6 if letter == "I" else 11.2 for letter in word) - 1.2
    shear = h * 0.18
    pitch = (w - shear - 2) / total
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    offset = 0
    for letter in word:
        for i, shape in enumerate(_LETTERS[letter]):
            pts = [
                (round((offset + x) * pitch + shear * (1 - y / 12)), round(y * h / 12))
                for x, y in shape
            ]
            pygame.draw.polygon(mask, (255, 255, 255, 255) if not i else (0, 0, 0, 0), pts)
        offset += 4.6 if letter == "I" else 11.2
    colors = ((122, 255, 236), (28, 198, 255)) if blue else ((255, 255, 255), (197, 224, 255))
    for y in range(h):
        mask.fill(mix(*colors, y / h), (0, y, w, 1), special_flags=pygame.BLEND_RGB_MULT)
    return pygame.transform.smoothscale(mask, (width, height))


def logo(c, x, y, large=False):
    for word, dx, dy, w, h, blue in (
        (("PACKET", 12, 0, 398, 77, False), ("CLICKER", 0, 86, 398, 77, True))
        if large
        else (("PACKET", 0, 0, 87, 17, False), ("CLICKER", 91, 0, 92, 17, True))
    ):
        img = wordmark(word, c.unit(w), c.unit(h), blue)
        if large:
            shadow = img.copy()
            shadow.fill(
                (18, 68, 127) if blue else (37, 78, 123), special_flags=pygame.BLEND_RGB_MULT
            )
            c.screen.blit(shadow, c.xy((x + dx - 1, y + dy + 5)))
        c.screen.blit(img, c.xy((x + dx, y + dy)))


def draw_city(c):
    """Lichter auf der Illustration folgen den Glasfasern zwischen den Türmen."""
    c.screen.blit(city(*c.screen.get_size()), (0, 0))
    if not c.motion:
        return
    t = c.time
    for i, (start, ctrl, end) in enumerate(
        (
            ((502, 256), (571, 183), (634, 200)),
            ((638, 175), (696, 157), (741, 183)),
            ((1086, 157), (1162, 131), (1229, 175)),
            ((1102, 100), (1189, 24), (1279, 44)),
        )
    ):
        u = (t * (0.26 + 0.02 * i) + i * 0.79) % 1
        x, y = bezier(start, ctrl, end, u)
        c.light(x, y, 13, (15, 75, 120))
        c.circle(WHITE, x, y, 1.5)
    for i in range(32):
        u = (0.1 * t + i * 0.38197) % 1
        x = (
            915
            + (184 + 118 * math.sin(i * 37) ** 2) * (-1 if i % 2 else 1)
            + 10 * math.sin(5 * u + i)
        )
        y = 420 - u * 405 + 40 * math.cos(i * 13.8)
        col = (25, 167, 224) if i % 5 else (249, 167, 94)
        rad = 1 + (i * 3 % 5)
        strength = math.sin(math.pi * u) ** 2
        if strength > 0.45:
            c.light(x, y, rad * 4, (4, 45, 80))
        r = max(1, c.unit(rad))
        c.screen.fill(mix((0, 0, 0), col, strength), (*c.xy((x, y)), r, r), pygame.BLEND_RGB_ADD)
    for x, y in ((559, 392), (635, 162), (1230, 35), (1147, 248)):
        if math.sin(t * 3 + x) > 0.72:
            c.light(x, y, 11, (161, 52, 23))


def bezier(a, b, d, u):
    v = 1 - u
    return (
        v * v * a[0] + 2 * v * u * b[0] + u * u * d[0],
        v * v * a[1] + 2 * v * u * b[1] + u * u * d[1],
    )
