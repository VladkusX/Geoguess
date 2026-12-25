"""Urlop: prośba z datami od-do, druga osoba zatwierdza.

Dyżur zostaje u osoby na urlopie, ale każdy termin wypadający w urlopie dostaje jeden dzień
gratis (core.apply_vacation_bonus). To nie jest przedłużenie, więc seria zostaje.
"""
from __future__ import annotations

import sqlite3
from datetime import date

from . import core
from .core import ApiError, Bus

MAX_DAYS = 60


def pretty(start: str, end: str) -> str:
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    first = f"{a.day}.{a.month:02d}"
    return first if a == b else f"{first}–{b.day}.{b.month:02d}"


def state(conn) -> list[dict]:
    rows = conn.execute(
        "SELECT v.*, u.name FROM vacations v JOIN users u ON u.id = v.user_id "
        "WHERE v.status IN ('pending', 'approved') AND v.end_date >= ? ORDER BY v.start_date, v.id",
        (core.now().date().isoformat(),),
    ).fetchall()
    return [
        {"id": r["id"], "user_id": r["user_id"], "user_name": r["name"], "start": r["start_date"],
         "end": r["end_date"], "status": r["status"]}
        for r in rows
    ]


def request(conn, bus: Bus, user: sqlite3.Row, start: str, end: str) -> dict:
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    if b < a:
        raise ApiError(400, "Urlop kończy się przed początkiem. Popraw daty.")
    if a < core.now().date():
        raise ApiError(400, "Urlop może zacząć się najwcześniej dziś")
    if (b - a).days >= MAX_DAYS:
        raise ApiError(400, f"Urlop może trwać najwyżej {MAX_DAYS} dni")
    partner = core.partner_of(conn, user["id"])
    if not partner:
        raise ApiError(400, "Brak drugiej osoby do zatwierdzenia")
    start, end = a.isoformat(), b.isoformat()
    if conn.execute(
        "SELECT 1 FROM vacations WHERE user_id = ? AND status IN ('pending', 'approved') "
        "AND start_date <= ? AND end_date >= ?", (user["id"], end, start),
    ).fetchone():
        raise ApiError(409, "Masz już urlop w tych dniach")
    cur = conn.execute(
        "INSERT INTO vacations (user_id, start_date, end_date, created_at) VALUES (?, ?, ?, ?)",
        (user["id"], start, end, core.now().isoformat()),
    )
    bus.notify(partner["id"], "vacation_request", f"🌴 {user['name']} chce urlop",
               f"Termin: {pretty(start, end)}. Za zgodą na każdą kuwetę w tym czasie jest dzień gratis.",
               vacation_id=cur.lastrowid)
    bus.state_changed()
    return {"id": cur.lastrowid}


def decide(conn, bus: Bus, user: sqlite3.Row, vacation_id: int, approve: bool) -> dict:
    v = conn.execute("SELECT * FROM vacations WHERE id = ?", (vacation_id,)).fetchone()
    if not v or v["status"] != "pending" or v["end_date"] < core.now().date().isoformat():
        raise ApiError(404, "Ta prośba o urlop jest już nieaktualna")
    if v["user_id"] == user["id"]:
        raise ApiError(403, "Nie zatwierdzisz urlopu sam(a) sobie, cwaniaku")
    status = "approved" if approve else "rejected"
    conn.execute("UPDATE vacations SET status = ?, decided_at = ? WHERE id = ?",
                 (status, core.now().isoformat(), vacation_id))
    when = pretty(v["start_date"], v["end_date"])
    if approve:
        core.apply_vacation_bonus(conn)
        bus.notify(v["user_id"], "vacation_decided", "🌴 Urlop zatwierdzony",
                   f"{user['name']} się zgadza na {when}. Na każdą kuwetę w urlopie masz dzień gratis.")
    else:
        bus.notify(v["user_id"], "vacation_decided", "Urlop odrzucony ✖",
                   f"{user['name']} mówi NIE na {when}. Kuweta sama się nie ogarnie.")
    bus.state_changed()
    return {"status": status}


def cancel(conn, bus: Bus, user: sqlite3.Row, vacation_id: int) -> dict:
    v = conn.execute("SELECT * FROM vacations WHERE id = ? AND user_id = ?", (vacation_id, user["id"])).fetchone()
    if not v or v["status"] not in ("pending", "approved"):
        raise ApiError(404, "Nie ma takiego urlopu")
    conn.execute("UPDATE vacations SET status = 'cancelled', decided_at = ? WHERE id = ?",
                 (core.now().isoformat(), vacation_id))
    core.revoke_vacation_bonus(conn, vacation_id)
    partner = core.partner_of(conn, user["id"])
    if partner and v["status"] == "approved":
        bus.notify(partner["id"], "vacation_decided", "Urlop odwołany",
                   f"{user['name']} odwołuje urlop {pretty(v['start_date'], v['end_date'])}.")
    bus.state_changed()
    return {"status": "cancelled"}
