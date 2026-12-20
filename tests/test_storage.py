"""Fehlerfälle am echten Dateisystem, ausschließlich im temporären Testordner."""

import json
from pathlib import Path

import pytest

import packet_clicker as pc
import packet_storage as storage


@pytest.fixture
def path(tmp_path, monkeypatch):
    dest = tmp_path / "packet_save.json"
    monkeypatch.setattr(pc, "SAVE_PATH", str(dest))
    return dest


def test_v1_migration_keeps_legacy_options_and_progress(path):
    legacy = {
        "version": 1,
        "packets": 90,
        "total": 123,
        "owned": {"hub": 1},
        "unlocked": ["hub"],
        "sfx_muted": True,
        "achievements": ["first_click"],
    }
    path.write_text(json.dumps(legacy), encoding="utf-8")
    game = pc.Game()
    assert game.sfx_muted and not game.music_muted
    assert (game.music_volume, game.sfx_volume, game.reduced_motion) == (60, 75, False)
    assert game.packets == 90 and game.unlocked == {"hub"}
    assert game.achievements >= {"first_buy", "first_click"} and not game.ach_toasts
    assert game.contract.progress == 0
    assert json.loads(path.read_bytes()) == legacy  # Migration erst im Speicher
    assert game.save()
    assert json.loads(path.read_bytes())["version"] == pc.SAVE_VERSION
    assert json.loads(path.with_suffix(".json.bak").read_bytes()) == legacy


@pytest.mark.parametrize("version", [0, 1])
def test_original_format_survives_later_autosaves(path, version):
    legacy = {"packets": 80, "owned": {"hub": 1}}
    if version:
        legacy["version"] = version
    data = json.dumps(legacy, indent=2).encode()
    path.write_bytes(data)
    game = pc.Game()
    for n in range(3):
        game.packets = 90 + n
        assert game.save()
    assert path.with_name(f"packet_save.json.v{version}.bak").read_bytes() == data
    assert json.loads(path.with_suffix(".json.bak").read_bytes())["packets"] == 91
    assert pc.Game().packets == 92


def test_overlapping_writers_cannot_pass_the_same_check(path, monkeypatch):
    from threading import Event

    first, second = pc.Game(), pc.Game()
    first.packets, second.packets = 101, 202
    started, release = Event(), Event()
    write = storage._write

    def wait_before_replace(target, data, **kwargs):
        if target == path and not started.is_set():
            started.set()
            if not release.wait(5):
                raise TimeoutError("Testfreigabe fehlt")
        return write(target, data, **kwargs)

    monkeypatch.setattr(storage, "_write", wait_before_replace)
    with storage.SaveWorker(first._slot) as first.writer:
        first.request_save()
        try:
            assert started.wait(5)
            assert not second.save()
            assert not path.exists()
        finally:
            release.set()
        assert first.writer.flush()
    assert not second.save() and "extern" in second.save_notice
    assert pc.Game().packets == 101
    assert path.read_bytes() == path.with_suffix(".json.bak").read_bytes()


def test_lock_released_after_exception(path):
    game = pc.Game()
    with pytest.raises(RuntimeError), storage._save_lock(path):
        assert not game.save()
        raise RuntimeError("Schreibabbruch")
    assert game.save() and not game.save_notice


def test_settings_roundtrip(path):
    game = pc.Game()
    game.music_volume, game.sfx_volume = 0, 100
    game.reduced_motion = game.music_muted = True
    game.fps_idx = len(pc.FPS_LIMITS) - 1
    assert game.save()
    resumed = pc.Game()
    assert (resumed.music_volume, resumed.sfx_volume) == (0, 100)
    assert resumed.reduced_motion and resumed.music_muted and not resumed.sfx_muted
    assert resumed.fps_idx == game.fps_idx


def test_bad_options_repaired_individually(path):
    path.write_text(
        json.dumps(
            {
                "packets": 22.5,
                "owned": {"hub": 8},
                "res_idx": -1,
                "fps_idx": 9999,
                "music_volume": 101,
                "sfx_volume": True,
                "fullscreen": "false",
                "reduced_motion": [],
                "music_muted": True,
                "sfx_muted": "0",
            }
        ),
        encoding="utf-8",
    )
    game = pc.Game()
    assert (game.res_idx, game.fps_idx, game.fullscreen) == (0, 1, False)
    assert (game.music_volume, game.sfx_volume, game.reduced_motion) == (60, 75, False)
    assert game.music_muted and not game.sfx_muted
    assert game.owned["hub"] == 8 and game.packets == 22.5


@pytest.mark.parametrize(
    "damaged",
    [
        b"{",
        b"[]",
        b"\xff",
        b'{"packets":true}',
        b'{"packets":NaN}',
        b'{"packets":1e999}',
        b'{"packets":13,"owned":{"hub":999999}}',
        b'{"packets":13,"rfc_upgrades":{"overclock":-1}}',
        b'{"packets":13,"achievements":[{}]}',
        b'{"packets":1,"research":"oops"}',
    ],
)
def test_corrupt_primary_loads_previous_generation_and_archives_original(path, damaged):
    game = pc.Game()
    game.packets = 10
    assert game.save()
    previous = path.read_bytes()
    game.packets = 30
    assert game.save()
    path.write_bytes(damaged)
    recovered = pc.Game()
    assert recovered.packets == 10 and "Sicherung" in recovered.save_notice
    recovered.packets += 5
    assert recovered.save()
    assert path.with_suffix(".json.bak").read_bytes() == previous
    assert [p.read_bytes() for p in path.parent.glob("*.corrupt-*")] == [damaged]
    assert pc.Game().packets == 15


def test_no_valid_save_keeps_defaults_and_both_originals(path):
    backup = path.with_suffix(".json.bak")
    path.write_bytes(b'{"packets":42,"owned":null}')
    backup.write_bytes(b"bad")
    originals = {path.read_bytes(), backup.read_bytes()}
    game = pc.Game()
    assert game.packets == 0 and game.owned == {} and game.show_intro
    assert game.save_notice and game.save()
    assert {p.read_bytes() for p in path.parent.glob("*.corrupt-*")} == originals
    assert pc.Game().save_notice == ""


def test_first_save_covers_a_lost_primary(path):
    game = pc.Game()
    game.packets = 7
    assert game.save()
    path.unlink()
    resumed = pc.Game()
    assert resumed.packets == 7 and resumed.save_notice
    assert resumed.save() and path.is_file()


def test_newer_save_is_not_downgraded_or_replaced_by_old_backup(path):
    data = {"version": pc.SAVE_VERSION + 1, "packets": 99, "future": {"x": 1}}
    path.write_text(json.dumps(data), encoding="utf-8")
    backup = path.with_suffix(".json.bak")
    backup.write_bytes(b'{"packets":5}')
    game = pc.Game()
    assert game.save_notice and not game.save()
    assert json.loads(path.read_bytes()) == data
    assert backup.read_bytes() == b'{"packets":5}'


def test_second_instance_cannot_overwrite_newer_progress(path):
    first, second = pc.Game(), pc.Game()
    first.packets = 100
    assert first.save()
    assert not second.save() and second.save_notice
    assert json.loads(path.read_bytes())["packets"] == 100


def test_failed_replace_and_retry(path, monkeypatch):
    game = pc.Game()
    game.packets = 123
    assert game.save()
    original = path.read_bytes()
    replace = storage.os.replace

    def deny_primary(src, destination):
        if Path(destination) == path:
            raise PermissionError("locked")
        replace(src, destination)

    game.packets = 456
    with monkeypatch.context() as m:
        m.setattr(storage.os, "replace", deny_primary)
        assert not game.save() and game.save_notice
    assert path.read_bytes() == path.with_suffix(".json.bak").read_bytes() == original
    assert not list(path.parent.glob("*.tmp-*"))
    assert game.save() and not game.save_notice
    assert pc.Game().packets == 456


def test_invalid_runtime_values_do_not_replace_the_last_save(path):
    game = pc.Game()
    assert game.save()
    original = path.read_bytes()
    game.packets = float("nan")
    assert not game.save()
    assert path.read_bytes() == original


def test_unreadable_primary_never_becomes_an_empty_save(path, monkeypatch):
    path.write_bytes(b'{"packets":90}')
    with monkeypatch.context() as m:

        def deny_read(_):
            raise PermissionError("denied")

        m.setattr(storage, "_read", deny_read)
        game = pc.Game()
    assert game.save_notice and not game.save()
    assert path.read_bytes() == b'{"packets":90}'


@pytest.mark.parametrize("last", [-10, 0, "0", True, float("nan"), 10**80])
def test_invalid_or_future_timestamps_do_not_create_offline_income(path, last):
    path.write_text(
        json.dumps({"packets": 5, "owned": {"hub": 2}, "last_played": last}), encoding="utf-8"
    )
    game = pc.Game()
    assert game.packets == 5 and not game.show_offline


def test_offline_autoresolver_uses_permanent_effects_only(path, monkeypatch):
    monkeypatch.setattr(pc.time, "time", lambda: 10_000.0)
    game = pc.Game()
    game.rfc_upgrades = {"autoresolver": 2}
    game.research_done = {"automation"}
    game.event = {"clk_m": 5.0}
    game.click_buff_until = pc.pygame.time.get_ticks() + 3000
    assert game.save()
    monkeypatch.setattr(pc.time, "time", lambda: 10_100.0)
    resumed = pc.Game()
    assert resumed.offline_gain == pytest.approx(200)
    assert resumed.packets == resumed.total_packets == resumed.offline_gain
    assert resumed.contract.ready
    assert resumed.save()
    assert pc.Game().packets == resumed.packets


def test_save_worker_keeps_only_last_waiting_copy(game, monkeypatch):
    from threading import Event

    started, release = Event(), Event()
    original = game._slot.save
    written = []

    def delayed(snapshot):
        started.set()
        if not release.wait(5):
            raise TimeoutError("Testfreigabe fehlt")
        written.append(snapshot)
        return original(snapshot)

    monkeypatch.setattr(game._slot, "save", delayed)
    with storage.SaveWorker(game._slot) as game.writer:
        game.request_save()
        try:
            assert started.wait(5)
            for i in range(1, 101):
                game.packets = i
                game.owned["hub"] = i
                game.rfc_upgrades["overclock"] = i
                game.training_best["dns"] = 2000 - i
                game.request_save()
            game.owned.clear()
            game.training_best.clear()
        finally:
            release.set()
        assert game.writer.flush()
    assert [s["packets"] for s in written] == [0, 100]
    assert not written[0]["owned"]
    assert written[1]["owned"] == {"hub": 100}
    assert written[1]["training_best"] == {"dns": 1900}
    assert pc.Game().rfc_upgrades == {"overclock": 100}


def test_final_save_has_priority_over_background_writes(game):
    with storage.SaveWorker(game._slot) as game.writer:
        for i in range(20):
            game.packets = i
            game.request_save()
        game.packets = 2026
        assert game.save_on_exit()
    assert pc.Game().packets == 2026


def test_background_conflict_never_overwrites_other_instance(path):
    game = pc.Game()
    with storage.SaveWorker(game._slot) as game.writer:
        game.request_save()
        assert game.writer.flush()
        external = b'{"packets": 468}'
        path.write_bytes(external)
        game.request_save()
        assert not game.writer.flush()
        assert game.save_notice and not game.save_on_exit()
    assert path.read_bytes() == external
