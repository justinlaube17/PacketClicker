"""Laufende Routing-Aufträge. Funktioniert auch ohne pygame und Systemuhr."""

from dataclasses import asdict, dataclass
from math import isclose, isfinite, log10

# Jeder Zielknoten wird zum nächsten Startpunkt. Die Strecken entsprechen
# den Verbindungen auf der Backbone-Karte. Es gibt keine Ablaufzeit.
PORTS = (
    "FRA",
    "ASH",
    "SJC",
    "TYO",
    "SIN",
    "SYD",
    "SIN",
    "BOM",
    "FRA",
    "GRU",
    "ASH",
    "LON",
    "FRA",
    "JNB",
)
STAGE_SECONDS = (40, 30, 45, 50, 60)


@dataclass
class RouteContract:
    """Ein fester Auftrag samt Zahl bereits abgeholter Lieferungen.

    Ziel und Bezahlung werden beim Start festgelegt. Spätere Käufe,
    temporäre Effekte und das Ausgeben von Paketen verschieben das Ziel
    damit nie. Ein Überschuss gehört weiterhin dem Spieler, startet aber
    vor dem Abholen keinen weiteren Auftrag.
    """

    completed: int
    target: int
    reward: int
    rfc_reward: int = 0
    progress: float = 0.0

    @classmethod
    def issue(cls, completed, pps, click, rfc_rate, *, starter=False):
        """Kalkuliert einen Auftrag aus den dauerhaften Produktionsraten.

        Der erste Auftrag ergänzt 12 selbst erzeugte Pakete auf den Preis
        eines Hubs. Danach wechseln sich kurze und längere Etappen ab.
        Ohne Hardware reichen 24 Klicks. Die regelmäßige Produktion reicht
        später allein für einen Abschluss nach rund einer Minute.
        """
        if starter:
            return cls(completed=0, target=12, reward=38)

        stage = completed % len(STAGE_SECONDS)
        seconds = STAGE_SECONDS[stage]
        amount = max(24 * click, seconds * pps)
        # Auf zwei signifikante Stellen abrunden. Wer nach 30 oder 60 s
        # zurückkommt, muss nicht wegen der Rundung länger warten.
        step = 10 ** max(0, int(log10(amount)) - 1)
        target = int(round(amount / step, 10)) * step
        # Jede fünfte Etappe gibt die doppelte Prämie.
        bonus = 2 if stage == len(STAGE_SECONDS) - 1 else 1
        reward = max(1, round(target * 0.20)) * bonus
        # Nach Prestige liefern starke Klicks oft schon in wenigen Sekunden.
        # Vier Klicks/s als Vergleichswert verhindern eine volle Minutenprämie
        # für diese kurzen Etappen. Es ist keine Mindestklickrate nötig.
        rfc_seconds = min(seconds, target / max(pps, 4 * click))
        rfc = int(rfc_seconds * rfc_rate * 0.15) * bonus
        return cls(completed, target, reward, rfc)

    @property
    def origin(self):
        return PORTS[self.completed % len(PORTS)]

    @property
    def destination(self):
        return PORTS[(self.completed + 1) % len(PORTS)]

    @property
    def ready(self):
        return self.progress >= self.target

    def advance(self, amount):
        """Gibt nur in dem Tick True zurück, der den Auftrag erfüllt."""
        if self.ready or amount <= 0 or not isfinite(amount):
            return False
        self.progress += amount
        if self.ready or isclose(self.progress, self.target, rel_tol=1e-12):
            self.progress = self.target
            return True
        return False

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        """Fehlt ein gültiger Auftrag, stellt das Spiel einen neuen aus."""
        if not isinstance(data, dict):
            return None
        for key in ("completed", "target", "reward", "rfc_reward"):
            value = data.get(key)
            if type(value) is not int or not 0 <= value <= 1e275:
                return None
        if not data["target"] or not data["reward"]:
            return None
        progress = data.get("progress")
        if type(progress) not in (int, float) or not 0 <= progress <= data["target"]:
            return None
        return cls(data["completed"], data["target"], data["reward"], data["rfc_reward"], progress)
