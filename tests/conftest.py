"""Pytest-Setup für Packet Clicker.

Muss VOR dem ersten ``import packet_clicker`` laufen: das Modul ruft beim
Import ``pygame.init()`` auf, daher brauchen wir
in CI/headless die Dummy-Treiber für Video und Audio.
"""

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

# Repo-Wurzel auf den Importpfad, damit `import packet_clicker` von überall geht.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame as pg
import pytest

import packet_clicker as pc


@pytest.fixture
def game(tmp_path, monkeypatch):
    """Frisches Game mit leerem Zustand und Save-Pfad in einem tmp-Verzeichnis.

    Der Save-Pfad zeigt auf eine (noch) nicht existierende Datei, damit
    ``Game.__init__`` mit Defaults startet statt das echte ``packet_save.json``
    des Spielers zu laden — und ``save()`` nichts Echtes überschreibt.
    """
    monkeypatch.setattr(pc, "SAVE_PATH", str(tmp_path / "packet_save.json"))
    g = pc.Game()
    return g


class Driver:
    """Virtuelle Uhr mit echten SDL-Eingaben und einem temporären Spielstand."""

    def __init__(self, monkeypatch, tmp_path):
        self.now = 10_000
        monkeypatch.setattr(pg.time, "get_ticks", lambda: self.now)
        monkeypatch.setattr(pc.time, "time", lambda: 1_800_000_000 + self.now / 1000)
        monkeypatch.setattr(pc, "SAVE_PATH", str(tmp_path / "packet_save.json"))
        self.g = pc.Game()

    def step(self, dt=16):
        self.now += dt
        pc.tick_game(self.g, dt)

    def draw(self):
        pc.draw_game(self.g, 16, (0, 0))

    def event(self, kind, **fields):
        pc.handle_event(self.g, pg.event.Event(kind, **fields))

    def key(self, key):
        self.event(pg.KEYDOWN, key=key)

    def point(self, kind, target):
        if isinstance(target, pg.Rect):
            target = target.center
        x, y = pc.ui.xy(target)
        a, b = pc.screen.get_abs_offset()
        self.event(kind, pos=(x + a, y + b), button=1)

    def click(self, target):
        self.point(pg.MOUSEBUTTONDOWN, target)
        self.point(pg.MOUSEBUTTONUP, target)

    def drag(self, start, end):
        self.point(pg.MOUSEBUTTONDOWN, start)
        self.point(pg.MOUSEMOTION, end)
        self.point(pg.MOUSEBUTTONUP, end)

    def play(self):
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        assert self.g.state == "playing" and pc._overlay(self.g) is None
        return self.g


@pytest.fixture
def ui(monkeypatch, tmp_path):
    return Driver(monkeypatch, tmp_path)
