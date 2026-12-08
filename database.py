"""SQLite persistence layer for Reflectors Event Booking System."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from booking_service import (
    PACKAGES,
    SLOTS,
    generate_booking_reference,
    has_slot_conflict,
)

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "reflectors.db"


def get_connection(db_path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Create a SQLite connection configured with Row factory."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str | Path = DEFAULT_DB_PATH, seed_demo: bool = True) -> None:
    """Initialize bookings table and optionally seed demo bookings if empty."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reference TEXT UNIQUE NOT NULL,
                customer_name TEXT NOT NULL,
                customer_email TEXT NOT NULL,
                customer_phone TEXT NOT NULL,
                event_date TEXT NOT NULL,
                slot_id TEXT NOT NULL,
                package_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                venue TEXT NOT NULL,
                guest_count INTEGER NOT NULL,
                extra_fog_lighting INTEGER NOT NULL DEFAULT 0,
                total_price INTEGER NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Confirmed',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()

        if seed_demo:
            count = conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
            if count == 0:
                _seed_initial_bookings(conn)


def _seed_initial_bookings(conn: sqlite3.Connection) -> None:
    """Insert a few realistic demo bookings so slots show live Available/Booked state."""
    today = date.today()
    tomorrow = (today + timedelta(days=1)).isoformat()
    day_after = (today + timedelta(days=2)).isoformat()
    now_iso = datetime.now(timezone.utc).isoformat()

    demo_rows = [
        (
            "REF-1042AA",
            "Arif Rahman",
            "arif.rahman@example.com",
            "+8801711223344",
            today.isoformat(),
            "evening",
            "premium_2",
            "Concert / Live Show",
            "ICCB Hall 3, Dhaka",
            450,
            1,
            22000,
            "Stage smoke + crimson truss requested.",
            "Confirmed",
            now_iso,
        ),
        (
            "REF-2088BB",
            "Nusrat Jahan",
            "nusrat.j@example.com",
            "+8801812334455",
            tomorrow,
            "morning",
            "basic_1",
            "University Fest",
            "North South Auditorium",
            120,
            0,
            4500,
            "Opening ceremony lighting and sound.",
            "Confirmed",
            now_iso,
        ),
        (
            "REF-3099CC",
            "Tanvir Ahmed",
            "tanvir.a@example.com",
            "+8801911556677",
            day_after,
            "afternoon",
            "premium_1",
            "Product Launch",
            "Radisson Blu Grand Ballroom",
            220,
            0,
            10500,
            "Dual-camera showcase coverage.",
            "Confirmed",
            now_iso,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO bookings (
            reference, customer_name, customer_email, customer_phone,
            event_date, slot_id, package_id, event_type, venue,
            guest_count, extra_fog_lighting, total_price, notes, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        demo_rows,
    )
    conn.commit()


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["extra_fog_lighting"] = bool(data["extra_fog_lighting"])
    pkg = PACKAGES.get(data["package_id"], {})
    data["package_name"] = pkg.get("name", data["package_id"])
    slot_info = next((s for s in SLOTS if s["id"] == data["slot_id"]), None)
    data["slot_label"] = slot_info["label"] if slot_info else data["slot_id"]
    data["slot_time"] = slot_info["time_range"] if slot_info else ""
    return data


def get_active_booked_slots(event_date: str, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, dict[str, str]]:
    """Return active (Confirmed) bookings keyed by slot_id for a date."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT slot_id, reference, package_id, event_type
            FROM bookings
            WHERE event_date = ? AND status = 'Confirmed'
            """,
            (event_date,),
        ).fetchall()
    return {row["slot_id"]: dict(row) for row in rows}


def get_slots_availability(event_date: str, db_path: str | Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Return all slots with computed availability and lock reasons for event_date."""
    booked_map = get_active_booked_slots(event_date, db_path=db_path)
    active_ids = set(booked_map.keys())
    result: list[dict[str, Any]] = []

    for slot in SLOTS:
        sid = slot["id"]
        conflict = has_slot_conflict(sid, active_ids)
        direct_booking = booked_map.get(sid)
        if direct_booking:
            status = "booked"
            reason = f"Booked ({direct_booking['event_type']})"
        elif conflict:
            status = "locked"
            reason = "Blocked by Full Day or partial slot booking"
        else:
            status = "available"
            reason = "Ready to reserve"

        result.append(
            {
                **slot,
                "status": status,
                "available": not conflict,
                "reason": reason,
            }
        )
    return result


def create_booking(cleaned_data: dict[str, Any], db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Persist a validated booking atomically after checking slot conflict."""
    with get_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        rows = conn.execute(
            """
            SELECT slot_id FROM bookings
            WHERE event_date = ? AND status = 'Confirmed'
            """,
            (cleaned_data["event_date"],),
        ).fetchall()
        active_slots = {r["slot_id"] for r in rows}

        if has_slot_conflict(cleaned_data["slot_id"], active_slots):
            conn.rollback()
            raise ValueError("Selected time slot is no longer available for this date.")

        reference = generate_booking_reference()
        created_at = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO bookings (
                reference, customer_name, customer_email, customer_phone,
                event_date, slot_id, package_id, event_type, venue,
                guest_count, extra_fog_lighting, total_price, notes, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Confirmed', ?)
            """,
            (
                reference,
                cleaned_data["customer_name"],
                cleaned_data["customer_email"],
                cleaned_data["customer_phone"],
                cleaned_data["event_date"],
                cleaned_data["slot_id"],
                cleaned_data["package_id"],
                cleaned_data["event_type"],
                cleaned_data["venue"],
                cleaned_data["guest_count"],
                1 if cleaned_data["extra_fog_lighting"] else 0,
                cleaned_data["total_price"],
                cleaned_data["notes"],
                created_at,
            ),
        )
        conn.commit()
        created_row = conn.execute(
            "SELECT * FROM bookings WHERE reference = ?", (reference,)
        ).fetchone()
        return _row_to_dict(created_row)


def get_booking_by_reference(reference: str, db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    """Fetch a single booking by its REF code."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM bookings WHERE UPPER(reference) = UPPER(?)",
            (reference.strip(),),
        ).fetchone()
    return _row_to_dict(row) if row else None


def list_bookings(limit: int = 25, db_path: str | Path = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Return recent bookings ordered newest first."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM bookings ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def cancel_booking(reference: str, db_path: str | Path = DEFAULT_DB_PATH) -> tuple[str, dict[str, Any] | None]:
    """Cancel an active booking. Returns ('ok'|'not_found'|'already_cancelled', booking)."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM bookings WHERE UPPER(reference) = UPPER(?)",
            (reference.strip(),),
        ).fetchone()
        if not row:
            return "not_found", None
        if row["status"] == "Cancelled":
            return "already_cancelled", _row_to_dict(row)
        conn.execute(
            "UPDATE bookings SET status = 'Cancelled' WHERE id = ?",
            (row["id"],),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM bookings WHERE id = ?", (row["id"],)).fetchone()
        return "ok", _row_to_dict(updated)
