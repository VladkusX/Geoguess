import json
from datetime import datetime, timedelta

import pytest

from app import core, schedule, vacation
from test_money import env, notes  # noqa: F401  (wspólna para testowa)


def d(n):
    return (core.now().date() + timedelta(days=n)).isoformat()


def noon(n):
    return datetime.combine(core.now().date() + timedelta(days=n), datetime.min.time(), core.TZ).replace(hour=12)


def set_due(conn, user, n):
    conn.execute("UPDATE household SET assignee_id = ?, due_date = ?, vacation_bonus_id = NULL", (user["id"], d(n)))


def due(conn):
    return core.household(conn)["due_date"]


def test_needs_partner_approval_and_gives_one_day(env):
    conn, bus, ua, ub, _ = env
    set_due(conn, ua, 1)
    vid = vacation.request(conn, bus, ua, d(0), d(5))["id"]
    assert any(n["kind"] == "vacation_request" and n["vacation_id"] == vid for n in notes(conn, ub["id"]))
    core.tick(conn, bus, noon(0))
    assert due(conn) == d(1)  # bez zgody nic się nie zmienia
    with pytest.raises(core.ApiError):
        vacation.decide(conn, bus, ua, vid, True)
    vacation.decide(conn, bus, ub, vid, True)
    assert due(conn) == d(2)
    core.tick(conn, bus, noon(0))
    assert due(conn) == d(2)  # tylko raz na dyżur
    assert core.tick(conn, bus, noon(1)) == []  # w pierwotnym terminie spokój
    assert core.tick(conn, bus, noon(2)) == [f"reminder:{ua['id']}:1"]
    assert "reminder:%d:4" % ua["id"] in core.tick(conn, bus, noon(3))  # potem normalne zasady


def test_streak_survives_and_partner_gets_no_bonus(env):
    conn, bus, ua, ub, _ = env
    set_due(conn, ua, -1)
    conn.execute(
        "INSERT INTO vacations (user_id, start_date, end_date, status, created_at) VALUES (?, ?, ?, 'approved', '')",
        (ua["id"], d(-3), d(5)))
    core.tick(conn, bus, noon(0))
    res = core.clean(conn, bus, ua)  # dzień po pierwotnym terminie
    out = core.review_cleaning(conn, bus, ub, res["cleaning_id"], True)
    assert out["on_time"] and core.streak(conn, ua["id"]) == 1
    assert out["next_due"] == d(2) == due(conn)  # druga osoba nie jest na urlopie
    res = core.clean(conn, bus, ub)
    out = core.review_cleaning(conn, bus, ua, res["cleaning_id"], True)
    assert out["next_due"] == d(3) == due(conn)  # kolejny dyżur w urlopie znów z dniem gratis


def test_reject_cancel_and_validation(env):
    conn, bus, ua, ub, _ = env
    set_due(conn, ua, 2)
    vid = vacation.request(conn, bus, ua, d(1), d(3))["id"]
    with pytest.raises(core.ApiError):
        vacation.request(conn, bus, ua, d(3), d(4))  # nakłada się
    vacation.decide(conn, bus, ub, vid, False)
    assert due(conn) == d(2) and vacation.state(conn) == []
    vid = vacation.request(conn, bus, ua, d(1), d(3))["id"]
    vacation.decide(conn, bus, ub, vid, True)
    assert due(conn) == d(3)
    with pytest.raises(core.ApiError):
        vacation.cancel(conn, bus, ub, vid)
    vacation.cancel(conn, bus, ua, vid)
    assert due(conn) == d(2)
    for bad in ((d(2), d(1)), (d(-1), d(1)), (d(0), d(60))):
        with pytest.raises(core.ApiError):
            vacation.request(conn, bus, ua, *bad)


def test_vacation_replaces_work_in_schedule(env):
    conn, bus, ua, ub, _ = env
    work = json.dumps(schedule.normalize_settings({"cycle": ["R"], "cycle_start": d(0)}))
    conn.execute("UPDATE users SET settings = ? WHERE id = ?", (work, ua["id"]))
    ua = conn.execute("SELECT * FROM users WHERE id = ?", (ua["id"],)).fetchone()
    vacation.decide(conn, bus, ub, vacation.request(conn, bus, ua, d(1), d(2))["id"], True)
    codes = [x["code"] for x in core.state(conn, ua)["upcoming"]][:4]
    assert codes == ["R", "U", "U", "R"]
    assert all(seg["kind"] != "work" for seg in core.state(conn, ua)["upcoming"][1]["timeline"])
    assert core.settings_of(ua)["overrides"] == {}  # zapisany grafik zostaje nietknięty


def on_leave(conn, user, a, b):
    conn.execute(
        "INSERT INTO vacations (user_id, start_date, end_date, status, created_at) VALUES (?, ?, ?, 'approved', '')",
        (user["id"], d(a), d(b)))


def test_partner_on_vacation_only_gets_a_tip(env):
    conn, bus, ua, ub, _ = env
    set_due(conn, ua, 0)
    on_leave(conn, ub, 0, 0)
    assert core.clean(conn, bus, ua)["status"] == "approved"
    assert core.household(conn)["assignee_id"] == ub["id"] and core.streak(conn, ua["id"]) == 1
    kinds = [n["kind"] for n in notes(conn, ub["id"])]
    assert "cleaned" in kinds and "review" not in kinds


def test_waiting_review_is_closed_when_vacation_starts(env):
    conn, bus, ua, ub, _ = env
    set_due(conn, ua, 0)
    on_leave(conn, ub, 1, 3)
    assert core.clean(conn, bus, ua)["status"] == "pending"  # dziś jeszcze nie urlop
    assert core.tick(conn, bus, noon(1)) == [f"cleaned:{ub['id']}"]
    assert core.pending_review(conn) is None and core.household(conn)["assignee_id"] == ub["id"]
