"""Versionierte Spielstände mit einer Rückfallkopie, unabhängig von Pygame."""

import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

SAVE_VERSION = 2
DEFAULT_MUSIC_VOLUME = 60
DEFAULT_SFX_VOLUME = 75


class NewerSave(ValueError):
    """Ein älteres Programm darf den neueren Spielstand nicht überschreiben."""


def _validate_progress(d):
    # Vor dem Übernehmen des ersten Feldes prüfen. Sonst kann z. B. ein kaputtes
    # owned-Dict erst beim nächsten Zeichnen oder beim Berechnen der Preise auffallen.
    if "packets" not in d:
        raise ValueError("Paketstand fehlt")
    for key in ("packets", "total", "rfc", "prestige_mult", "play_secs"):
        value = d.get(key, 1)
        minimum = 1 if key == "prestige_mult" else 0
        # Reserve für Multiplikatoren, Offline-Gutschriften und Preisberechnung.
        if type(value) not in (int, float) or not minimum <= value <= 1e275:
            raise ValueError(key)
    for key in (
        "prestige",
        "total_clicks",
        "minigames_won",
        "hs_success",
        "best_combo",
        "events_seen",
    ):
        value = d.get(key, 0)
        if type(value) is not int or not 0 <= value <= 2**63 - 1:
            raise ValueError(key)
    # Die Preise steigen mit 1.2**Anzahl bzw. bis zu 1.7**Stufe.
    for key, limit in (("owned", 3400), ("rfc_upgrades", 1200)):
        levels = d.get(key, {})
        if not isinstance(levels, dict) or any(
            type(v) is not int or not 0 <= v <= limit for v in levels.values()
        ):
            raise ValueError(key)
    for key in ("research", "unlocked", "mg_tutorials_seen", "achievements"):
        ids = d.get(key, [])
        if not isinstance(ids, list) or not all(isinstance(s, str) for s in ids):
            raise ValueError(key)


def migrate_save(d: dict) -> dict:
    """Prüft den Spielstand und migriert ihn schrittweise im Speicher."""
    if not isinstance(d, dict):
        raise TypeError("Kein Spielstand")
    version = d.get("version", 0)
    if type(version) is not int or version < 0:
        raise ValueError("Version ungültig")
    if version > SAVE_VERSION:
        raise NewerSave(version)
    _validate_progress(d)
    if version < 1:
        # Vor Einführung der Challenges waren gekaufte Tiers immer zugänglich.
        owned = d.get("owned", {})
        unlocked = set(d.get("unlocked", ["hub"]))
        unlocked.update(uid for uid, count in owned.items() if count > 0)
        d["unlocked"] = sorted(unlocked)
        if owned.get("firewall", 0) > 0:
            d["rfc_unlocked"] = True
            d.setdefault("show_rfc_intro", False)
    if version < 2:
        d.setdefault("music_volume", DEFAULT_MUSIC_VOLUME)
        d.setdefault("sfx_volume", DEFAULT_SFX_VOLUME)
        d.setdefault("reduced_motion", False)
        d.setdefault("contract", None)
    d["version"] = SAVE_VERSION
    return d


def _read(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


@contextmanager
def _save_lock(path):
    """Prüfung und Austausch gegen zeitgleiche Schreiber absichern.

    Die separate Datei bleibt auch bei os.replace am selben Ort. Der Kernel
    gibt die Sperre mit dem Handle frei, auch wenn der Prozess abstürzt.
    """
    with path.with_name(path.name + ".lock").open("a+b") as lockfile:
        if os.name == "nt":
            import msvcrt

            lockfile.seek(0)
            msvcrt.locking(lockfile.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _write(path, data, *, archive=False):
    """Erst vollständig auf denselben Datenträger schreiben, dann austauschen.

    Beschädigte Originale bleiben unter eigenem Namen zur Reparatur erhalten.
    Unter Windows muss die temporäre Datei vor os.replace geschlossen sein.
    """
    prefix = path.name + (".corrupt-" if archive else ".tmp-")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=prefix, delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        if not archive:
            os.replace(temporary, path)
    except OSError:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise


class SaveSlot:
    """Hauptdatei und letzte lesbare Generation, gebunden an eine Spielsitzung."""

    def __init__(self, path):
        self.path = Path(path)
        self.backup = self.path.with_name(self.path.name + ".bak")
        self.notice = ""
        self._readonly = False
        self._original = None
        self._invalid = {}
        self._loaded_from = None
        self._legacy = None

    def load(self):
        for path in (self.path, self.backup):
            try:
                data = _read(path)
                if path == self.path:
                    self._original = data
                if data is None:
                    continue
                raw = json.loads(data)
                version = raw.get("version", 0) if isinstance(raw, dict) else None
                state = migrate_save(raw)
            except NewerSave:
                self.notice = "Neuere Spielversion nötig · Speichern gesperrt"
                self._readonly = True
                return None
            except OSError:
                self.notice = "Lesefehler · Speichern gesperrt"
                self._readonly = True
                return None
            except (TypeError, ValueError, RecursionError):
                self._invalid[path] = data
                self.notice = "Spielstand beschädigt · Original bleibt erhalten"
                continue
            self._loaded_from = path
            if version < SAVE_VERSION:
                self._legacy = (version, data)
            if path == self.backup:
                self.notice = "Spielstand aus Sicherung geladen"
            return state
        return None

    def save(self, state):
        if self._readonly:
            return False
        try:
            _validate_progress(state)
            data = json.dumps(state, allow_nan=False, separators=(",", ":")).encode()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with _save_lock(self.path):
                return self._save_locked(data)
        except (OSError, ValueError, TypeError, RecursionError):
            self.notice = "Speichern fehlgeschlagen"
            return False

    def _save_locked(self, data):
        if _read(self.path) != self._original:
            self.notice = "Spielstand extern geändert · Speichern gesperrt"
            self._readonly = True
            return False
        if self._legacy is not None:
            # Das Original im alten Format überlebt auch den zweiten Autosave.
            version, original = self._legacy
            archive = self.path.with_name(f"{self.path.name}.v{version}.bak")
            if not archive.exists():
                _write(archive, original)
            self._legacy = None
        for path, raw in list(self._invalid.items()):
            _write(path, raw, archive=True)
            del self._invalid[path]
        if self._loaded_from == self.path:
            _write(self.backup, self._original)
        # Bei einer Wiederherstellung bleibt die gute Sicherung intakt.
        first_save = self._loaded_from is None
        _write(self.path, data)
        self._original = data
        self._loaded_from = self.path
        self.notice = ""
        if first_save:
            # Auch ein einzelner Save lässt sich nach einer Beschädigung retten.
            try:
                _write(self.backup, data)
            except OSError:
                self.notice = "Gespeichert · Sicherung fehlgeschlagen"
        return True


class SaveWorker:
    """Ein Schreiber, maximal ein wartender Stand. Nur der Hauptthread reicht ein.

    Während fsync läuft, ersetzen weitere Anfragen den noch nicht geschriebenen
    Stand. Der nächste Auftrag nimmt den jüngsten vollständigen Schnappschuss.
    Vor einem expliziten Speichern am Spielende wartet flush auf beide Aufträge.
    """

    def __init__(self, slot):
        self.slot = slot
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Spielstand")
        self._lock = Lock()
        self._pending = None
        self._last = None

    def request(self, snapshot):
        with self._lock:
            submit = self._pending is None
            self._pending = snapshot
        if submit:
            self._last = self._pool.submit(self._write_latest)

    def _write_latest(self):
        with self._lock:
            snapshot = self._pending
            self._pending = None
        return self.slot.save(snapshot)

    def flush(self):
        return self._last is None or self._last.result()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._pool.shutdown(wait=True)
