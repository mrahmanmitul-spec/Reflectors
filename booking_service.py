"""Domain configuration, validation, conflict detection, and pricing for Reflectors."""

from __future__ import annotations

import re
import secrets
from datetime import date, datetime
from typing import Any

PACKAGES: dict[str, dict[str, Any]] = {
    "basic_1": {
        "id": "basic_1",
        "tier": "Basic",
        "name": "Basic Combo 1",
        "price": 4500,
        "tagline": "Essential Event Coverage & Ambient Setup",
        "duration_note": "Single Slot Coverage",
        "features": [
            "Standard Reflectors Crimson Ambient Lighting",
            "2-Speaker PA Sound System + 1 Wireless Mic",
            "1 Event Photographer (100 Edited Photos)",
            "Digital Cloud Gallery Delivery (72 hrs)",
        ],
    },
    "basic_2": {
        "id": "basic_2",
        "tier": "Basic",
        "name": "Basic Combo 2",
        "price": 9500,
        "tagline": "Enhanced Combo with Audio-Visual & Highlight Reel",
        "duration_note": "Extended Setup & Coverage",
        "features": [
            "Multi-Zone Black/Red Stage Wash & Spotlight Rig",
            "4-Speaker Concert Audio Rig + 2 Wireless Mics",
            "Photo + HD Videography (150 Photos + 3-min Reel)",
            "On-Site Sound & Lighting Technician",
        ],
    },
    "premium_1": {
        "id": "premium_1",
        "tier": "Premium",
        "name": "Premium 1",
        "price": 10500,
        "tagline": "Signature Production Package for Mid-Scale Events",
        "duration_note": "Priority Crew & Dual-Cam",
        "features": [
            "Signature Reflectors DMX Truss & Kinetic Red Lighting",
            "Pro Line-Array Audio + DJ Console Integration",
            "Dual-Camera Cinema Crew + Same-Week Edit",
            "Dedicated Floor Coordinator & Priority Support",
        ],
    },
    "premium_2": {
        "id": "premium_2",
        "tier": "Premium",
        "name": "Premium 2",
        "price": 20500,
        "tagline": "Flagship Full-Scale Production & Creative Direction",
        "duration_note": "Full Crew & Executive Direction",
        "features": [
            "Custom 3D Stage Design, LED Backdrop & Cold Sparks",
            "Full Concert-Grade Sound & Acoustic Engineering",
            "3-Cam 4K Cinema Crew + Drone + Full Documentary Edit",
            "Executive Event Director + Unlimited Raw Archive",
        ],
    },
}

SLOTS: list[dict[str, str]] = [
    {
        "id": "morning",
        "label": "Morning Session",
        "time_range": "09:00 AM - 01:00 PM",
        "badge": "4 Hours",
    },
    {
        "id": "afternoon",
        "label": "Afternoon Session",
        "time_range": "02:00 PM - 06:00 PM",
        "badge": "4 Hours",
    },
    {
        "id": "evening",
        "label": "Evening Prime",
        "time_range": "07:00 PM - 11:00 PM",
        "badge": "4 Hours",
    },
    {
        "id": "fullday",
        "label": "Full Day Lockout",
        "time_range": "09:00 AM - 11:00 PM",
        "badge": "All Day",
    },
]

VALID_SLOT_IDS = {slot["id"] for slot in SLOTS}
EVENT_TYPES = [
    "Corporate Gala",
    "Concert / Live Show",
    "University Fest",
    "Wedding / Reception",
    "Product Launch",
    "Private Party",
]

MIN_GUESTS = 10
MAX_GUESTS = 2000
ADDON_EXTRA_FOG_LIGHT_PRICE = 1500

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_PHONE_RE = re.compile(r"^\+?[0-9\-\s]{8,18}$")


def generate_booking_reference() -> str:
    """Return a unique uppercase booking reference like REF-A1B2C3."""
    return f"REF-{secrets.token_hex(3).upper()}"


def calculate_total_price(package_id: str, extra_fog_lighting: bool = False) -> int:
    """Compute booking total from a validated package ID and optional add-on."""
    if package_id not in PACKAGES:
        raise ValueError(f"Unknown package: {package_id}")
    base_price = int(PACKAGES[package_id]["price"])
    return base_price + (ADDON_EXTRA_FOG_LIGHT_PRICE if extra_fog_lighting else 0)


def has_slot_conflict(requested_slot_id: str, active_booked_slots: set[str]) -> bool:
    """Determine whether requested_slot_id conflicts with already booked slots on a date.

    Rule:
    - Exact slot match is always a conflict.
    - 'fullday' conflicts with any partial slot ('morning', 'afternoon', 'evening').
    - Any partial slot conflicts with an already booked 'fullday' slot.
    """
    if requested_slot_id in active_booked_slots:
        return True
    if requested_slot_id == "fullday" and len(active_booked_slots) > 0:
        return True
    if requested_slot_id != "fullday" and "fullday" in active_booked_slots:
        return True
    return False


def validate_booking_input(payload: dict[str, Any], today: date | None = None) -> tuple[bool, list[str], dict[str, Any]]:
    """Validate and normalize booking request fields.

    Returns (is_valid, errors, cleaned_data).
    """
    errors: list[str] = []
    ref_today = today or date.today()

    customer_name = str(payload.get("customer_name", "")).strip()
    customer_email = str(payload.get("customer_email", "")).strip()
    customer_phone = str(payload.get("customer_phone", "")).strip()
    event_date_raw = str(payload.get("event_date", "")).strip()
    slot_id = str(payload.get("slot_id", "")).strip()
    package_id = str(payload.get("package_id", "")).strip()
    event_type = str(payload.get("event_type", "")).strip()
    venue = str(payload.get("venue", "")).strip()
    notes = str(payload.get("notes", "")).strip()
    extra_fog_lighting = bool(payload.get("extra_fog_lighting", False))

    if len(customer_name) < 2 or len(customer_name) > 80:
        errors.append("Customer name must be between 2 and 80 characters.")

    if not _EMAIL_RE.match(customer_email):
        errors.append("Please enter a valid email address.")

    if not _PHONE_RE.match(customer_phone):
        errors.append("Phone number must contain 8 to 18 digits/symbols.")

    parsed_date: date | None = None
    try:
        parsed_date = datetime.strptime(event_date_raw, "%Y-%m-%d").date()
        if parsed_date < ref_today:
            errors.append("Event date cannot be in the past.")
    except ValueError:
        errors.append("Event date must be in YYYY-MM-DD format.")

    if slot_id not in VALID_SLOT_IDS:
        errors.append("Selected time slot is invalid.")

    if package_id not in PACKAGES:
        errors.append("Selected booking package is invalid.")

    if event_type not in EVENT_TYPES:
        errors.append("Selected event type is invalid.")

    if len(venue) < 3 or len(venue) > 120:
        errors.append("Venue name must be between 3 and 120 characters.")

    try:
        guest_count = int(payload.get("guest_count", 0))
    except (TypeError, ValueError):
        guest_count = -1

    if guest_count < MIN_GUESTS or guest_count > MAX_GUESTS:
        errors.append(f"Guest count must be between {MIN_GUESTS} and {MAX_GUESTS}.")

    if len(notes) > 400:
        errors.append("Notes cannot exceed 400 characters.")

    if errors:
        return False, errors, {}

    total_price = calculate_total_price(package_id, extra_fog_lighting=extra_fog_lighting)
    cleaned = {
        "customer_name": customer_name,
        "customer_email": customer_email.lower(),
        "customer_phone": customer_phone,
        "event_date": parsed_date.isoformat(),
        "slot_id": slot_id,
        "package_id": package_id,
        "event_type": event_type,
        "venue": venue,
        "guest_count": guest_count,
        "extra_fog_lighting": extra_fog_lighting,
        "total_price": total_price,
        "notes": notes,
    }
    return True, [], cleaned
