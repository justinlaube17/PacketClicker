"""Reproduzierbare Aufgaben und Lösungen aus den sichtbaren Spieldaten."""

import ipaddress
import itertools
import math
import random

import pytest

import packet_challenges as challenges
import packet_clicker as pc


@pytest.fixture(autouse=True)
def challenge_rng(monkeypatch):
    monkeypatch.setattr(pc, "random", random.Random(2026))
    monkeypatch.setattr(challenges, "random", pc.random)


def _route_for_destination(ip):
    address = ipaddress.IPv4Address(ip)
    networks = [ipaddress.IPv4Network(r["label"]) for r in pc._rt_routes()]
    matches = [i for i, net in enumerate(networks) if address in net]
    return max(matches, key=lambda i: networks[i].prefixlen)


def test_routes_match_their_labels_even_with_the_default_first(monkeypatch):
    monkeypatch.setattr(challenges, "_RT_ROUTES", list(reversed(pc._rt_routes())))
    ips = [
        "10.0.0.0",
        "10.255.255.255",
        "192.168.0.0",
        "192.168.255.255",
        "192.167.255.255",
        "192.169.0.0",
        "192.0.2.1",
    ]
    ips.extend(pc._rt_random_ip() for _ in range(250))
    for ip in ips:
        assert pc._rt_match_route(ip) == _route_for_destination(ip)


def test_dns_has_one_distinct_answer_for_every_record():
    seen = set()
    for _ in range(300):
        query = pc._dns_make_query()
        zone = {rec["name"]: rec["ip"] for rec in query["zone"]}
        assert len(zone) == len(set(query["options"])) == pc.MG_DNS_ZONE_N
        assert set(query["options"]) == set(zone.values())
        assert query["options"][query["correct"]] == zone[query["name"]]
        seen.add(query["correct"])
    assert seen == set(range(pc.MG_DNS_ZONE_N))


def _visible_matches(packet, rules):
    """Unabhängige Auswertung der im Spiel beschriebenen Filter."""
    tcp = packet["proto"] == "TCP"
    port = packet["dst_port"]
    matches = {
        "telnet": tcp and port == 23,
        "rdp": tcp and port == 3389,
        "icmp": packet["proto"] == "ICMP",
        "privsrc": ipaddress.IPv4Address(packet["src_ip"]) in ipaddress.IPv4Network("10.0.0.0/8"),
        "web": tcp and port in (80, 443),
        "dns": port == 53,
        "nmap": tcp and packet["flags"] == "SYN+FIN",
    }
    return [i for i, rule in enumerate(rules) if matches[rule["id"]]]


def test_firewall_every_permitted_rule_order_and_default():
    observed = set()
    for rules in itertools.permutations(pc.PI_RULES_POOL, 3):
        if len({r["verdict"] for r in rules}) < 2:
            continue
        for score in range(pc.MG_PI_GOAL):
            packet = pc._pi_make_packet(rules, score)
            assert bool(packet["flags"]) == (packet["proto"] == "TCP")
            assert bool(packet["dst_port"]) == (packet["proto"] != "ICMP")
            matches = _visible_matches(packet, rules)
            assert packet["matched_rule"] == (matches[0] if matches else -1)
            expected = rules[matches[0]]["verdict"] if matches else "drop"
            assert packet["expected"] == expected
            observed.add((len(matches), expected))
    # Beide Reihenfolgen widersprechender Filter kommen tatsächlich vor.
    assert {(0, "drop"), (1, "allow"), (1, "drop"), (2, "allow"), (2, "drop")} <= observed


def test_firewall_rules_are_unambiguous():
    for _ in range(100):
        rules = pc._pi_build_rules()
        assert len({r["id"] for r in rules}) == 3
        assert {r["verdict"] for r in rules} == {"allow", "drop"}
        for r in rules:
            assert r["text"].startswith(r["verdict"].upper())
            if r["id"] in {"rdp", "telnet", "web", "nmap"}:
                assert "TCP" in r["text"]


def test_balancer_lightest_pool_always_has_time_to_accept():
    # Obere Schranke für die sortierten Lasten bei optimaler Verteilung.
    # Maximalgewichte und die kürzeste Feedbackpause erhöhen jede Komponente.
    # Das Modell überfüllt sogar rechnerisch den Pool, statt auf Platz zu
    # warten. Eine echte Wartezeit kann den nächsten Schritt nur erleichtern.
    loads = [0.0] * pc.MG_LB_POOLS
    for i in range(pc.MG_LB_GOAL):
        loads = [max(0, load - 500 * pc.MG_LB_DRAIN) for load in loads]
        loads[0] += math.ceil(pc.MG_LB_W_BASE + i * pc.MG_LB_W_STEP + pc.MG_LB_W_JITTER)
        wait_ms = max(0, (loads[0] - 100) / pc.MG_LB_DRAIN)
        timer = pc.MG_LB_TIME_BASE - (pc.MG_LB_TIME_BASE - pc.MG_LB_TIME_MIN) * i / pc.MG_LB_GOAL
        assert int(timer) - wait_ms >= 500
        loads.sort()


def test_all_six_challenges_playable_using_displayed_information(game, monkeypatch):
    now = pc.pygame.time.get_ticks()
    monkeypatch.setattr(pc.pygame.time, "get_ticks", lambda: now)

    def step(ms):
        nonlocal now
        now += ms
        game.update(ms)

    for uid in pc.TIER_CHALLENGE:
        game.start_minigame(uid)
        assert game.begin_challenge()
        mg = game.minigame
        lives = mg["lives"]
        if uid == "hub":
            assert len({c["start_pos"] for c in mg["cables"]}) == 3
            for cable in mg["cables"]:
                game.cp_pickup(cable["start_pos"])
                game.cp_release(pc._cp_socket_pos(cable["pc_idx"]))
        elif uid == "switch":
            for _ in range(pc.MG_FF_GOAL * 30):
                step(120)
                frame = mg["frame"]
                if frame:
                    port = pc.MG_FF_PORTS.index(frame["port"])
                    if port != frame["col"]:
                        game.mg_move(1 if port > frame["col"] else -1)
                if mg["result"]:
                    break
        elif uid == "router":
            for _ in range(pc.MG_RT_GOAL):
                step(800)
                game.rt_click(_route_for_destination(mg["packet_ip"]))
        elif uid == "firewall":
            for _ in range(pc.MG_PI_GOAL):
                step(1000)
                matches = _visible_matches(mg["packet"], mg["rules"])
                game.pi_decide(mg["rules"][matches[0]]["verdict"] if matches else "drop")
        elif uid == "dns":
            for _ in range(pc.MG_DNS_GOAL):
                step(800)
                q = mg["query"]
                ip = next(r["ip"] for r in q["zone"] if r["name"] == q["name"])
                game.dns_pick(q["options"].index(ip))
        elif uid == "loadbal":
            monkeypatch.setattr(pc.random, "uniform", lambda lo, hi: hi)
            for i in range(pc.MG_LB_GOAL):
                step(501 if i else 600)
                lowest = min(mg["loads"])
                excess = lowest + mg["request"]["weight"] - 100
                if excess > 0:
                    step(math.ceil(excess / pc.MG_LB_DRAIN) + 1)
                game.lb_assign(mg["loads"].index(min(mg["loads"])))
        assert mg["lives"] == lives and mg["result"] == "won"
        step(pc.MG_RESULT_DELAY)
        assert game.minigame is None and uid in game.unlocked
