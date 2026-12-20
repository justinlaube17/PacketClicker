"""Klangbank für Packet Clicker. Die Synthese läuft einmal beim Start.

Die 16-Bit-Samples werden mit der Standardbibliothek erzeugt. Die Wiedergabe
benötigt weder NumPy noch einen eigenen Thread im Spiel.
"""

import math
import random
from array import array
from functools import lru_cache

import pygame

# Feste Kanäle und Spitzenpegel. Auch mit zwei schnellen Klicks, zwei
# Antworten, einem Hinweis, zwei Belohnungen und Musik bleibt Reserve.
TAP = ((0, 1), 0.099)
UI = ((2,), 0.064)
ACTION = ((3, 4), 0.099)
NOTICE = ((5,), 0.088)
REWARD = ((6, 7), 0.114)
INTRO_GAIN, LOOP_GAIN = 0.12, 0.218

# Dauer, Anschlag, Abklingzeit des Tonhöhenverlaufs (ms), Verstimmung
# beim Anschlag, FM-Frequenzverhältnis, FM-Index und Rauschanteil.
_VOICES = {
    "tap": (54, 0.38, 4.2, 0.43, 3.410, 1.15, 0.55),
    "pin": (24, 0.20, 2, 0.32, 2.430, 1.90, 1.0),
    "key": (72, 0.65, 8, -0.08, 2.010, 0.74, 0.14),
    "bell": (215, 1.3, 14, 0.012, 3.009, 0.84, 0.02),
    "link": (340, 2.5, 42, -0.008, 2.010, 0.70, 0.01),
    "bass": (530, 6.0, 65, 0.10, 1.990, 0.63, 0.00),
    "surge": (595, 228, 129, -0.89, 2.010, 0.78, 0.50),
    "reset": (152, 1.3, 10, 0.15, 1.820, 1.00, 0.18),
}


def _note(rate, voice, midi):
    """Einzelton mit moduliertem Anschlag und weichem Ende."""
    duration, attack, glide, bend, ratio, fm, noise = _VOICES[voice]
    length = round(rate * duration / 1000)
    step = math.tau * 440 * 2 ** ((midi - 69) / 12) / rate
    phase = 0.0
    level = transient = 1.0
    sustain = voice in ("link", "bass", "surge")
    decay = math.exp((-3.9 if sustain else -5.4) / (length - rate * attack / 1000))
    relax = math.exp(-1000 / (rate * glide))
    rise = 1000 / (rate * attack)
    release = 1000 / (rate * (52 if sustain else 4))
    # Keine Nebenwirkungen auf die Zufallsfolge von Events und Minispielen.
    rand = random.Random(midi).random
    sin = math.sin
    wave = []
    for i in range(length):
        x = sin(phase + (0.22 + 0.78 * transient) * fm * sin(phase * ratio))
        if voice == "link":
            x += 0.28 * sin(phase * 1.006)
        elif voice == "tap":
            x += (0.41 * transient + 0.18) * sin(phase * 5.71)
        elif voice == "reset":
            x = math.tanh(1.74 * x + 0.45 * sin(phase * 2.95)) * (0.76 + 0.24 * sin(phase * 0.24))
        if noise:
            x += (rand() * 2 - 1) * noise * transient
        wave.append(x * level * min(1.0, i * rise, (length - 1 - i) * release))
        phase += step * (1 + bend * transient)
        if i * rise >= 1:
            level *= decay
        transient *= relax
    return wave


def _build_bank(rate, channels):
    """Mischt Phrasen aus einzelnen Noten im tatsächlichen SDL-Mixerformat."""
    bank = {}

    @lru_cache(None)
    def note(voice, pitch):
        return _note(rate, voice, pitch)

    def add(name, bus, *parts):
        # Einsatz in ms, Stimme, MIDI-Note, relativer Pegel, Stereoposition.
        score = []
        for ms, voice, pitch, gain, pan in parts:
            wave = note(voice, pitch)
            score.append((round(ms * rate / 1000), wave, gain, pan))
            if voice == "link":
                # Kurzes Echo auf der gegenüberliegenden Seite.
                score.append((round((ms + 92) * rate / 1000), wave, gain * 0.19, -pan))
        size = max(start + len(wave) for start, wave, _, _ in score)
        mix = [0.0] * (size * channels)
        for start, wave, gain, pan in score:
            if channels == 1:
                for i, sample in enumerate(wave, start):
                    mix[i] += sample * gain
            else:
                left, right = gain * (1 - pan), gain * (1 + pan)
                i = start * 2
                for sample in wave:
                    mix[i] += sample * left
                    mix[i + 1] += sample * right
                    i += 2
        peak = max(max(mix), -min(mix))
        scale = bus[1] * 32767 / peak
        pcm = array("h", (int(sample * scale) for sample in mix))
        variants = bank.setdefault(name, (bus[0], []))[1]
        variants.append(pygame.mixer.Sound(buffer=pcm))

    # Der Klick besteht aus Taster und Kontakten. Beim Boost klingt er nach.
    for i, pitch in enumerate((51, 53, 50, 54, 52)):
        tap = (0, "tap", pitch, 1, 0)
        pin = (6 + i, "pin", 82 - i, 0.78, -0.09)
        add("click", TAP, tap, pin, (18, "pin", 92 - i, 0.36, 0.08))
        add("boost", TAP, tap, pin, (17, "key", 78, 0.32, 0.14))
    add("ui", UI, (0, "key", 66, 1, 0), (11, "pin", 79, 0.55, 0.1))
    add("back", UI, (0, "tap", 54, 1, 0), (16, "pin", 63, 0.36, 0))
    add("pickup", UI, (0, "pin", 66, 1, 0), (8, "tap", 44, 0.6, 0))
    add("move", UI, (0, "key", 59, 1, 0))
    add("plug", ACTION, (0, "pin", 66, 1, 0), (16, "tap", 47, 1, 0), (41, "key", 71, 0.73, 0.12))
    add(
        "filter",
        ACTION,
        (0, "reset", 57, 0.82, 0),
        (8, "pin", 85, 0.72, 0.1),
        (47, "pin", 74, 0.65, -0.1),
    )
    add("error", ACTION, (0, "reset", 51, 1, 0), (65, "reset", 47, 0.77, 0))
    add("syn", ACTION, (0, "bell", 66, 1, -0.2))
    add("synack", ACTION, (0, "bell", 71, 1, 0.2))
    for pitch in (66, 71, 73, 78):
        add("correct", ACTION, (0, "key", 54, 0.55, 0), (9, "bell", pitch, 1, 0))

    # H, Cis und Fis verbinden die beiden Musiktitel. Die Töne eines
    # Motivs antworten leicht nach links und rechts versetzt.
    def motif(name, bus, voice, spacing, *pitches):
        add(
            name,
            bus,
            *(
                (i * spacing, voice, p, 0.93**i, 0.14 if i % 2 else -0.14)
                for i, p in enumerate(pitches)
            ),
        )

    add(
        "buy",
        ACTION,
        (0, "pin", 69, 0.62, 0),
        (20, "bell", 59, 1, -0.12),
        (79, "bell", 66, 0.91, 0.12),
    )
    add(
        "bulk",
        ACTION,
        (0, "pin", 69, 0.62, 0),
        (17, "bell", 59, 1, -0.12),
        (62, "bell", 66, 0.91, 0.12),
        (121, "bell", 71, 0.85, -0.12),
    )
    motif("challenge", ACTION, "bell", 65, 54, 59, 66)
    motif("hs_start", NOTICE, "key", 96, 71, 71)
    motif("decision", NOTICE, "bell", 93, 66, 73)
    motif("event_pos", NOTICE, "link", 90, 66, 71, 78)
    motif("event_neg", NOTICE, "reset", 140, 54, 54, 47)
    motif("achievement", NOTICE, "link", 57, 71, 78, 83)
    add(
        "route_ready",
        NOTICE,
        (0, "bell", 71, 1, -0.12),
        (63, "bell", 66, 0.8, 0.12),
        (166, "bell", 73, 0.76, -0.08),
    )
    add(
        "route_claim",
        REWARD,
        (0, "tap", 47, 0.86, 0),
        (16, "link", 59, 0.93, -0.2),
        (72, "link", 66, 0.8, 0.2),
        (128, "link", 73, 0.76, -0.1),
        (224, "link", 78, 0.68, 0.14),
    )
    add(
        "start",
        REWARD,
        (0, "bass", 47, 0.9, 0),
        (0, "surge", 74, 0.28, 0),
        (50, "bell", 59, 0.62, -0.18),
        (119, "link", 66, 0.8, 0.2),
        (232, "link", 71, 0.65, -0.1),
    )
    add(
        "research",
        REWARD,
        (0, "key", 66, 0.92, -0.2),
        (58, "key", 73, 0.69, 0.2),
        (118, "key", 78, 0.62, -0.2),
        (208, "link", 71, 0.75, 0.2),
        (296, "link", 78, 0.7, 0.1),
    )
    motif("link", REWARD, "link", 55, 73, 78)
    add(
        "perfect",
        REWARD,
        (0, "link", 73, 1, -0.2),
        (68, "link", 78, 0.82, 0.16),
        (156, "link", 83, 0.72, -0.12),
        (228, "link", 90, 0.44, 0.12),
    )
    add(
        "win",
        REWARD,
        (0, "bass", 47, 1, 0),
        (25, "surge", 80, 0.28, 0),
        (26, "link", 59, 0.8, -0.12),
        (121, "link", 71, 0.8, 0.12),
        (162, "link", 66, 0.55, -0.12),
        (260, "link", 78, 0.9, 0.16),
        (360, "link", 83, 0.55, 0),
    )
    add(
        "lose",
        REWARD,
        (0, "reset", 54, 1, 0),
        (88, "reset", 47, 0.8, -0.12),
        (206, "bass", 42, 1, 0.12),
    )
    add(
        "prestige",
        REWARD,
        (0, "bass", 47, 1, 0),
        (25, "surge", 80, 0.36, 0),
        (56, "link", 59, 0.8, -0.2),
        (126, "link", 66, 0.7, 0.2),
        (196, "link", 73, 0.7, -0.2),
        (280, "bass", 59, 0.65, 0),
        (280, "link", 78, 0.7, 0.2),
        (430, "link", 83, 0.55, -0.2),
        (530, "link", 90, 0.28, 0.2),
    )
    note.cache_clear()
    return bank


class PacketAudio:
    """Ein Mixer für die Sitzung. Stummschalten erhält die Musikposition."""

    def __init__(self):
        self.bank = {}
        self._indices = {}
        self._music = self._effects = 0.0
        self._track_gain = 0.0
        try:
            fmt = pygame.mixer.get_init()
            if fmt and fmt[1] == -16 and fmt[2] in (1, 2):
                self.bank = _build_bank(fmt[0], fmt[2])
        except (pygame.error, NotImplementedError):
            pass  # Auch ohne Audiogerät spielbar.

    def _music_gain(self):
        # SDL_mixer hat 128 Lautstärkestufen. Nur 0 % und Stumm sind lautlos.
        level = self._track_gain * self._music
        return max(1 / 128, level) if level else 0.0

    def set_music(self, percent):
        self._music = min(100, max(0, percent)) / 100
        try:
            if pygame.mixer.get_init():
                pygame.mixer.music.set_volume(self._music_gain())
        except (pygame.error, NotImplementedError):
            pass

    def set_effects(self, percent):
        self._effects = min(100, max(0, percent)) / 100
        try:
            if self.bank and pygame.mixer.get_init():
                for _, sounds in self.bank.values():
                    for sound in sounds:
                        sound.set_volume(self._effects)
                        if not self._effects:
                            sound.stop()
        except pygame.error:
            pass

    def play(self, name):
        if not self._effects or name not in self.bank:
            return
        indices, sounds = self.bank[name]
        try:
            for idx in indices:
                channel = pygame.mixer.Channel(idx)
                if not channel.get_busy():
                    i = self._indices.get(name, 0)
                    channel.play(sounds[i])
                    self._indices[name] = (i + 1) % len(sounds)
                    return
            # Eine kurze Serie von Forschungs- oder Kaufaktionen darf die
            # wichtige Abschlussmelodie nicht verdrängen.
            if indices == REWARD[0]:
                channel = pygame.mixer.Channel(indices[0])
                if not channel.get_queue():
                    channel.queue(sounds[0])
        except pygame.error:
            pass

    def _track(self, path, gain, end_event=0):
        try:
            if not pygame.mixer.get_init():
                return False
            music = pygame.mixer.music
            music.set_endevent(0)
            music.load(path)
            self._track_gain = gain
            music.set_volume(self._music_gain())
            music.set_endevent(end_event)
            music.play(loops=0 if end_event else -1)
            return True
        except (pygame.error, NotImplementedError, OSError):
            return False  # Fehlender Titel oder nicht unterstützter Codec.

    def start(self, intro, loop, end_event):
        if not self._track(intro, INTRO_GAIN, end_event):
            self.loop(loop)

    def loop(self, path):
        self._track(path, LOOP_GAIN)
