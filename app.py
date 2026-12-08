"""Flask application and REST API for Reflectors Event Booking System."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from booking_service import (
    ADDON_EXTRA_FOG_LIGHT_PRICE,
    EVENT_TYPES,
    MAX_GUESTS,
    MIN_GUESTS,
    PACKAGES,
    validate_booking_input,
)
from database import (
    DEFAULT_DB_PATH,
    cancel_booking,
    create_booking,
    get_booking_by_reference,
    get_slots_availability,
    init_db,
    list_bookings,
)


def create_app(db_path: str | Path = DEFAULT_DB_PATH, seed_demo: bool = True) -> Flask:
    """Application factory for Reflectors Event Booking System."""
    app = Flask(__name__)
    app.config["DB_PATH"] = str(db_path)

    init_db(db_path=db_path, seed_demo=seed_demo)

    @app.get("/")
    def index():
        today = date.today()
        quick_dates = [
            {
                "iso": (today + timedelta(days=offset)).isoformat(),
                "day_name": (today + timedelta(days=offset)).strftime("%a"),
                "day_num": (today + timedelta(days=offset)).strftime("%d"),
                "month": (today + timedelta(days=offset)).strftime("%b"),
            }
            for offset in range(7)
        ]
        return render_template(
            "index.html",
            packages=list(PACKAGES.values()),
            event_types=EVENT_TYPES,
            quick_dates=quick_dates,
            today_iso=today.isoformat(),
            min_guests=MIN_GUESTS,
            max_guests=MAX_GUESTS,
            addon_price=ADDON_EXTRA_FOG_LIGHT_PRICE,
        )

    @app.get("/api/packages")
    def api_packages():
        return jsonify({"packages": list(PACKAGES.values())})

    @app.get("/api/slots")
    def api_slots():
        event_date = request.args.get("date", "").strip() or date.today().isoformat()
        try:
            datetime.strptime(event_date, "%Y-%m-%d")
        except ValueError:
            return jsonify({"error": "Invalid date format. Expected YYYY-MM-DD."}), 400

        slots = get_slots_availability(event_date, db_path=app.config["DB_PATH"])
        return jsonify({"date": event_date, "slots": slots})

    @app.get("/api/bookings")
    def api_list_bookings():
        bookings = list_bookings(limit=30, db_path=app.config["DB_PATH"])
        return jsonify({"bookings": bookings})

    @app.get("/api/bookings/<reference>")
    def api_get_booking(reference: str):
        booking = get_booking_by_reference(reference, db_path=app.config["DB_PATH"])
        if not booking:
            return jsonify({"error": "Booking reference not found."}), 404
        return jsonify({"booking": booking})

    @app.post("/api/bookings")
    def api_create_booking():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"error": "Invalid or missing JSON payload."}), 400

        is_valid, errors, cleaned = validate_booking_input(payload)
        if not is_valid:
            return jsonify({"error": errors[0], "errors": errors}), 400

        try:
            booking = create_booking(cleaned, db_path=app.config["DB_PATH"])
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 409

        return jsonify({"message": "Booking confirmed!", "booking": booking}), 201

    @app.patch("/api/bookings/<reference>/cancel")
    def api_cancel_booking(reference: str):
        outcome, booking = cancel_booking(reference, db_path=app.config["DB_PATH"])
        if outcome == "not_found":
            return jsonify({"error": "Booking reference not found."}), 404
        if outcome == "already_cancelled":
            return jsonify({"error": "Booking is already cancelled.", "booking": booking}), 409
        return jsonify({"message": "Booking cancelled and slot released.", "booking": booking})

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=True)
