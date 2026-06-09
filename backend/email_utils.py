import base64
from io import BytesIO
from typing import Sequence

import qrcode
import requests

from .config import SENDGRID_API_KEY, SENDGRID_FROM_EMAIL


def _post_sendgrid(payload: dict) -> bool:
    if not SENDGRID_API_KEY or not SENDGRID_FROM_EMAIL:
        print("Email skipped: SENDGRID_API_KEY or SENDGRID_FROM_EMAIL is not configured.")
        return False

    response = requests.post(
        "https://api.sendgrid.com/v3/mail/send",
        json=payload,
        headers={"Authorization": f"Bearer {SENDGRID_API_KEY}"},
        timeout=15,
    )
    response.raise_for_status()
    return True


def send_email_with_qr(to_email: str, booking_id: str, event_name: str, seats: Sequence[str]) -> bool:
    qr_data = f"Booking ID: {booking_id}\nEvent: {event_name}\nSeats: {', '.join(seats)}"
    qr = qrcode.make(qr_data)
    buffer = BytesIO()
    qr.save(buffer, format="PNG")
    encoded_image = base64.b64encode(buffer.getvalue()).decode("utf-8")

    payload = {
        "personalizations": [{
            "to": [{"email": to_email}],
            "subject": "Your CinemaTick Booking Confirmation",
        }],
        "from": {"email": SENDGRID_FROM_EMAIL},
        "content": [{
            "type": "text/plain",
            "value": (
                "Thanks for booking with CinemaTick!\n\n"
                f"Event: {event_name}\n"
                f"Seats: {', '.join(seats)}\n"
                f"Booking ID: {booking_id}\n\n"
                "Your ticket QR is attached."
            ),
        }],
        "attachments": [{
            "content": encoded_image,
            "type": "image/png",
            "filename": "ticket_qr.png",
        }],
    }
    try:
        return _post_sendgrid(payload)
    except Exception as exc:
        print(f"Booking email failed: {exc}")
        return False


def send_cancellation_email(to_email: str, booking_id: str, event_name: str) -> bool:
    payload = {
        "personalizations": [{
            "to": [{"email": to_email}],
            "subject": "CinemaTick Booking Cancelled",
        }],
        "from": {"email": SENDGRID_FROM_EMAIL},
        "content": [{
            "type": "text/plain",
            "value": (
                f"Your booking for '{event_name}' with ID {booking_id} has been cancelled.\n\n"
                "We hope to see you again soon."
            ),
        }],
    }
    try:
        return _post_sendgrid(payload)
    except Exception as exc:
        print(f"Cancellation email failed: {exc}")
        return False
