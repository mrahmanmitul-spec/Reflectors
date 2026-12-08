# Reflectors — Event Booking & Interactive Slot System

A full-stack web application for **Reflectors**, built with a bold **Black & Red** visual theme, real-time interactable time slots, tiered event packages, SQLite persistence, and an automated `pytest` suite aligned with **CSE-469 (Software Testing & Quality Assurance)**.

## Packages & Pricing

| Package | Tier | Price (BDT) | Highlights |
| :--- | :--- | ---: | :--- |
| **Basic Combo 1** | Basic | ৳4,500 | Standard lighting, 2-speaker PA, 100 edited photos |
| **Basic Combo 2** | Basic | ৳9,500 | Multi-zone stage wash, 4-speaker audio, photo + 3-min reel |
| **Premium 1** | Premium | ৳10,500 | DMX truss & kinetic red lighting, pro line-array, dual-cam |
| **Premium 2** | Premium | ৳20,500 | Custom 3D stage, LED backdrop, 3-cam 4K + drone + director |

*(Optional Add-On: Cryo Fog & Crimson Laser Rig +৳1,500)*

## Interactive Slot Rules
Each date exposes 4 interactable slots:
- **Morning Session** (`09:00 AM - 01:00 PM`)
- **Afternoon Session** (`02:00 PM - 06:00 PM`)
- **Evening Prime** (`07:00 PM - 11:00 PM`)
- **Full Day Lockout** (`09:00 AM - 11:00 PM`)

Booking **Full Day Lockout** automatically locks all three partial sessions on that date; booking any partial session locks **Full Day Lockout**. Cancelling a booking immediately frees the slot.

## Running Locally

```bash
cd reflectors-event-booking
pip install -r requirements.txt
python app.py
```
Then open `http://127.0.0.1:5050` in your browser.

## Running the Test Suite

```bash
pytest -v
```
