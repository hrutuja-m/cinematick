"""CinemaTick FastAPI backend.

A complete academic-friendly backend for an event ticket booking system using Neo4j.
The graph model is:

    (User)-[:BOOKED]->(Event)
    (Event)-[:HELD_AT]->(Venue)
    (Event)-[:BELONGS_TO]->(Category)

Bookings are stored as relationship properties so the project clearly demonstrates
Neo4j relationship modeling instead of treating Neo4j like a plain key-value store.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import FastAPI, Form, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError
from pydantic import BaseModel, EmailStr, Field, field_validator

from .config import NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER
from .email_utils import send_cancellation_email, send_email_with_qr
from .security import hash_password, verify_password

app = FastAPI(
    title="CinemaTick API",
    version="2.0.0",
    description="FastAPI + Neo4j backend for the CinemaTick database design project.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

VIP_ROWS = {"A", "B"}
VALID_SEAT_PATTERN = re.compile(r"^[A-F](10|[1-9])$")


class EventRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    date: str = Field(description="YYYY-MM-DD")
    time: str = Field(description="HH:MM")
    venue: str = Field(min_length=2, max_length=100)
    category: str = Field(min_length=2, max_length=50)
    total_seats: int = Field(gt=0, le=300)
    vip_price: float = Field(ge=0)
    standard_price: float = Field(ge=0)
    description: str = ""

    @field_validator("name", "venue", "category")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("date")
    @classmethod
    def validate_date(cls, value: str) -> str:
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("date must use YYYY-MM-DD format") from exc
        return value

    @field_validator("time")
    @classmethod
    def validate_time(cls, value: str) -> str:
        try:
            datetime.strptime(value, "%H:%M")
        except ValueError as exc:
            raise ValueError("time must use HH:MM format") from exc
        return value


class EventUpdateRequest(BaseModel):
    original_name: str
    name: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None
    venue: Optional[str] = None
    category: Optional[str] = None
    total_seats: Optional[int] = Field(default=None, gt=0, le=300)
    vip_price: Optional[float] = Field(default=None, ge=0)
    standard_price: Optional[float] = Field(default=None, ge=0)
    description: Optional[str] = None


class BookingRequest(BaseModel):
    user_email: EmailStr
    event_name: str
    seats: list[str]

    @field_validator("seats")
    @classmethod
    def validate_seats(cls, seats: list[str]) -> list[str]:
        cleaned = [seat.strip().upper() for seat in seats]
        if not cleaned:
            raise ValueError("select at least one seat")
        if len(cleaned) != len(set(cleaned)):
            raise ValueError("duplicate seats selected")
        invalid = [seat for seat in cleaned if not VALID_SEAT_PATTERN.match(seat)]
        if invalid:
            raise ValueError(f"invalid seats: {', '.join(invalid)}")
        return cleaned


class CancelRequest(BaseModel):
    booking_id: str


class DeleteEventRequest(BaseModel):
    name: str


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _seat_type(seat: str) -> str:
    return "VIP" if seat[:1] in VIP_ROWS else "Standard"


def _seat_info(seats: list[str]) -> list[dict[str, str]]:
    return [{"seat": seat, "type": _seat_type(seat)} for seat in seats]


def _price_for_seats(seats: list[str], vip_price: float, standard_price: float) -> float:
    return float(sum(vip_price if _seat_type(seat) == "VIP" else standard_price for seat in seats))


def _parse_seat_info(value: Any) -> list[dict[str, str]]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return []
    return []


@app.on_event("startup")
def initialize_database() -> None:
    """Create constraints so duplicates do not quietly break the demo."""
    statements = [
        "CREATE CONSTRAINT user_email_unique IF NOT EXISTS FOR (u:User) REQUIRE u.email IS UNIQUE",
        "CREATE CONSTRAINT event_name_unique IF NOT EXISTS FOR (e:Event) REQUIRE e.name IS UNIQUE",
        "CREATE CONSTRAINT venue_name_unique IF NOT EXISTS FOR (v:Venue) REQUIRE v.name IS UNIQUE",
        "CREATE CONSTRAINT category_name_unique IF NOT EXISTS FOR (c:Category) REQUIRE c.name IS UNIQUE",
    ]
    with driver.session() as session:
        for statement in statements:
            session.run(statement)


@app.on_event("shutdown")
def close_driver() -> None:
    driver.close()


@app.get("/health")
def health_check() -> dict[str, str]:
    try:
        with driver.session() as session:
            session.run("RETURN 1").single()
        return {"status": "ok", "database": "connected"}
    except Neo4jError:
        return {"status": "degraded", "database": "not connected"}


@app.post("/register")
def register_user(
    name: str = Form(...),
    email: EmailStr = Form(...),
    phone: str = Form(...),
    password: str = Form(...),
    is_admin: bool = Form(False),
) -> dict[str, str]:
    if len(password) < 4:
        raise HTTPException(status_code=400, detail="Password must be at least 4 characters for demo use")

    with driver.session() as session:
        existing = session.run("MATCH (u:User {email: $email}) RETURN u", email=str(email).lower()).single()
        if existing:
            raise HTTPException(status_code=400, detail="User already exists")
        session.run(
            """
            CREATE (u:User {
                name: $name,
                email: $email,
                phone: $phone,
                password_hash: $password_hash,
                is_admin: $is_admin,
                created_at: $created_at
            })
            """,
            name=name.strip(),
            email=str(email).lower(),
            phone=phone.strip(),
            password_hash=hash_password(password),
            is_admin=is_admin,
            created_at=_now_iso(),
        )
    return {"message": "User registered"}


@app.post("/login")
def login_user(email: EmailStr = Form(...), password: str = Form(...)) -> dict[str, Any]:
    with driver.session() as session:
        result = session.run(
            """
            MATCH (u:User {email: $email})
            RETURN u.name AS name, u.email AS email, u.phone AS phone,
                   coalesce(u.is_admin, false) AS is_admin,
                   coalesce(u.password_hash, u.password, '') AS stored_password
            """,
            email=str(email).lower(),
        ).single()

        if not result or not verify_password(password, result["stored_password"]):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        # Auto-migrate old plain-text demo passwords to hashed passwords after a successful login.
        if not str(result["stored_password"]).startswith("pbkdf2_sha256$"):
            session.run(
                "MATCH (u:User {email: $email}) REMOVE u.password SET u.password_hash = $password_hash",
                email=str(email).lower(),
                password_hash=hash_password(password),
            )

    data = dict(result)
    data.pop("stored_password", None)
    return data


@app.get("/events")
def get_events(category: Optional[str] = Query(None), search: Optional[str] = Query(None)) -> list[dict[str, Any]]:
    with driver.session() as session:
        result = session.run(
            """
            MATCH (e:Event)-[:HELD_AT]->(v:Venue)
            OPTIONAL MATCH (e)-[:BELONGS_TO]->(c:Category)
            OPTIONAL MATCH (:User)-[b:BOOKED {status: 'CONFIRMED'}]->(e)
            WITH e, v, c, coalesce(sum(size(b.seats)), 0) AS booked_count
            WHERE ($category IS NULL OR toLower(c.name) = toLower($category))
              AND ($search IS NULL OR toLower(e.name) CONTAINS toLower($search)
                   OR toLower(v.name) CONTAINS toLower($search)
                   OR toLower(c.name) CONTAINS toLower($search))
            RETURN e.name AS name, e.date AS date, e.time AS time,
                   e.total_seats AS total_seats,
                   e.total_seats - booked_count AS seats,
                   booked_count AS booked_seats,
                   v.name AS venue,
                   e.vip_price AS vip_price, e.standard_price AS standard_price,
                   c.name AS category, coalesce(e.description, '') AS description
            ORDER BY e.date, e.time, e.name
            """,
            category=category,
            search=search,
        )
        return [dict(record) for record in result]


@app.get("/event/{event_name}")
def get_event_by_name(event_name: str) -> dict[str, Any]:
    with driver.session() as session:
        result = session.run(
            """
            MATCH (e:Event {name: $event_name})-[:HELD_AT]->(v:Venue)
            OPTIONAL MATCH (e)-[:BELONGS_TO]->(c:Category)
            OPTIONAL MATCH (:User)-[b:BOOKED {status: 'CONFIRMED'}]->(e)
            WITH e, v, c, coalesce(sum(size(b.seats)), 0) AS booked_count
            RETURN e.name AS name, e.date AS date, e.time AS time,
                   e.total_seats AS total_seats,
                   e.total_seats - booked_count AS seats,
                   booked_count AS booked_seats,
                   e.vip_price AS vip_price,
                   e.standard_price AS standard_price, v.name AS venue,
                   c.name AS category, coalesce(e.description, '') AS description
            """,
            event_name=event_name,
        ).single()
    if not result:
        raise HTTPException(status_code=404, detail="Event not found")
    return dict(result)


@app.post("/add-event")
def add_event(req: EventRequest) -> dict[str, str]:
    with driver.session() as session:
        existing = session.run("MATCH (e:Event {name: $name}) RETURN e", name=req.name).single()
        if existing:
            raise HTTPException(status_code=400, detail="Event already exists")
        session.run(
            """
            MERGE (v:Venue {name: $venue})
            MERGE (c:Category {name: $category})
            CREATE (e:Event {
                name: $name,
                date: $date,
                time: $time,
                total_seats: $total_seats,
                vip_price: $vip_price,
                standard_price: $standard_price,
                description: $description,
                created_at: $created_at
            })
            MERGE (e)-[:HELD_AT]->(v)
            MERGE (e)-[:BELONGS_TO]->(c)
            """,
            **req.model_dump(),
            created_at=_now_iso(),
        )
    return {"message": "Event added"}


@app.post("/update-event")
def update_event(req: EventUpdateRequest) -> dict[str, str]:
    event_props = {
        key: value
        for key, value in req.model_dump().items()
        if key not in {"original_name", "venue", "category"} and value is not None
    }
    if not event_props and req.venue is None and req.category is None:
        raise HTTPException(status_code=400, detail="No fields to update")

    with driver.session() as session:
        existing = session.run("MATCH (e:Event {name: $name}) RETURN e", name=req.original_name).single()
        if not existing:
            raise HTTPException(status_code=404, detail="Event not found")

        if "total_seats" in event_props:
            booked_count = session.run(
                """
                MATCH (:User)-[b:BOOKED {status: 'CONFIRMED'}]->(e:Event {name: $name})
                RETURN coalesce(sum(size(b.seats)), 0) AS booked_count
                """,
                name=req.original_name,
            ).single()["booked_count"]
            if event_props["total_seats"] < booked_count:
                raise HTTPException(
                    status_code=400,
                    detail=f"Total seats cannot be lower than currently booked seats ({booked_count})",
                )

        if event_props:
            set_clause = ", ".join([f"e.{key} = ${key}" for key in event_props])
            session.run(
                f"MATCH (e:Event {{name: $original_name}}) SET {set_clause}, e.updated_at = $updated_at",
                **event_props,
                original_name=req.original_name,
                updated_at=_now_iso(),
            )

        current_name = event_props.get("name", req.original_name)
        if req.venue is not None:
            session.run(
                """
                MATCH (e:Event {name: $event_name})
                OPTIONAL MATCH (e)-[old:HELD_AT]->(:Venue)
                DELETE old
                MERGE (v:Venue {name: $venue})
                MERGE (e)-[:HELD_AT]->(v)
                """,
                event_name=current_name,
                venue=req.venue.strip(),
            )
        if req.category is not None:
            session.run(
                """
                MATCH (e:Event {name: $event_name})
                OPTIONAL MATCH (e)-[old:BELONGS_TO]->(:Category)
                DELETE old
                MERGE (c:Category {name: $category})
                MERGE (e)-[:BELONGS_TO]->(c)
                """,
                event_name=current_name,
                category=req.category.strip(),
            )

    return {"message": "Event updated successfully"}


@app.delete("/event/{event_name}")
def delete_event(event_name: str) -> dict[str, str]:
    with driver.session() as session:
        active = session.run(
            """
            MATCH (:User)-[b:BOOKED {status: 'CONFIRMED'}]->(e:Event {name: $event_name})
            RETURN count(b) AS active_bookings
            """,
            event_name=event_name,
        ).single()["active_bookings"]
        if active > 0:
            raise HTTPException(status_code=400, detail="Cannot delete event with confirmed bookings")
        result = session.run(
            "MATCH (e:Event {name: $event_name}) DETACH DELETE e RETURN count(e) AS deleted",
            event_name=event_name,
        ).single()
    if result["deleted"] == 0:
        raise HTTPException(status_code=404, detail="Event not found")
    return {"message": "Event deleted"}


@app.post("/book")
def book_event(req: BookingRequest) -> dict[str, Any]:
    booking_id = str(uuid.uuid4())[:8].upper()

    with driver.session() as session:
        user = session.run("MATCH (u:User {email: $email}) RETURN u", email=str(req.user_email).lower()).single()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        event = session.run(
            """
            MATCH (e:Event {name: $event_name})
            RETURN e.name AS name, e.total_seats AS total_seats,
                   e.vip_price AS vip_price, e.standard_price AS standard_price
            """,
            event_name=req.event_name,
        ).single()
        if not event:
            raise HTTPException(status_code=404, detail="Event not found")

        existing = session.run(
            """
            MATCH (:User)-[b:BOOKED {status: 'CONFIRMED'}]->(e:Event {name: $event_name})
            RETURN b.seats AS seats
            """,
            event_name=req.event_name,
        )
        already_booked = {seat for record in existing for seat in (record["seats"] or [])}
        conflicts = sorted(set(req.seats).intersection(already_booked))
        if conflicts:
            raise HTTPException(status_code=409, detail=f"Seats already booked: {', '.join(conflicts)}")

        total_booked = len(already_booked)
        if total_booked + len(req.seats) > int(event["total_seats"]):
            raise HTTPException(status_code=400, detail="Not enough seats available")

        seat_info = _seat_info(req.seats)
        total_price = _price_for_seats(req.seats, float(event["vip_price"]), float(event["standard_price"]))
        session.run(
            """
            MATCH (u:User {email: $user_email}), (e:Event {name: $event_name})
            CREATE (u)-[:BOOKED {
                booking_id: $booking_id,
                seats: $seats,
                seat_info: $seat_info,
                total_price: $total_price,
                status: 'CONFIRMED',
                booked_at: $booked_at
            }]->(e)
            """,
            user_email=str(req.user_email).lower(),
            event_name=req.event_name,
            booking_id=booking_id,
            seats=req.seats,
            seat_info=json.dumps(seat_info),
            total_price=total_price,
            booked_at=_now_iso(),
        )

    send_email_with_qr(str(req.user_email), booking_id, req.event_name, req.seats)
    return {"message": "Booking successful", "booking_id": booking_id, "total_price": total_price}


@app.post("/cancel")
def cancel_booking(req: CancelRequest) -> dict[str, str]:
    with driver.session() as session:
        booking = session.run(
            """
            MATCH (u:User)-[b:BOOKED {booking_id: $booking_id}]->(e:Event)
            RETURN u.email AS email, e.name AS event, b.status AS status
            """,
            booking_id=req.booking_id,
        ).single()
        if not booking:
            raise HTTPException(status_code=404, detail="Booking not found")
        if booking["status"] == "CANCELLED":
            raise HTTPException(status_code=400, detail="Booking is already cancelled")

        session.run(
            """
            MATCH (:User)-[b:BOOKED {booking_id: $booking_id}]->(:Event)
            SET b.status = 'CANCELLED', b.cancelled_at = $cancelled_at
            """,
            booking_id=req.booking_id,
            cancelled_at=_now_iso(),
        )

    send_cancellation_email(booking["email"], req.booking_id, booking["event"])
    return {"message": "Booking cancelled"}


@app.get("/bookings/{user_email}")
def get_user_bookings(user_email: str) -> list[dict[str, Any]]:
    with driver.session() as session:
        result = session.run(
            """
            MATCH (u:User {email: $user_email})-[b:BOOKED]->(e:Event)-[:HELD_AT]->(v:Venue)
            OPTIONAL MATCH (e)-[:BELONGS_TO]->(c:Category)
            RETURN b.booking_id AS booking_id, e.name AS event, e.date AS date,
                   e.time AS time, b.seats AS seats, b.seat_info AS seat_info,
                   b.total_price AS total_price, b.status AS status,
                   b.booked_at AS booked_at, b.cancelled_at AS cancelled_at,
                   v.name AS venue, c.name AS category
            ORDER BY b.booked_at DESC
            """,
            user_email=user_email.lower(),
        )
        bookings = []
        for record in result:
            data = dict(record)
            data["seat_info"] = _parse_seat_info(data.get("seat_info"))
            data["status"] = data.get("status") or "CONFIRMED"
            bookings.append(data)
        return bookings


@app.get("/booked-seats/{event_name}")
def get_booked_seats(event_name: str) -> list[str]:
    with driver.session() as session:
        result = session.run(
            """
            MATCH (:User)-[b:BOOKED {status: 'CONFIRMED'}]->(e:Event {name: $event_name})
            RETURN b.seats AS seats
            """,
            event_name=event_name,
        )
        booked: list[str] = []
        for record in result:
            booked.extend(record["seats"] or [])
        return sorted(set(booked))


@app.get("/categories")
def get_categories() -> list[str]:
    with driver.session() as session:
        result = session.run("MATCH (c:Category) RETURN c.name AS name ORDER BY c.name")
        return [record["name"] for record in result if record["name"]]


@app.get("/venues")
def get_venues() -> list[str]:
    with driver.session() as session:
        result = session.run("MATCH (v:Venue) RETURN v.name AS name ORDER BY v.name")
        return [record["name"] for record in result if record["name"]]


@app.get("/users")
def get_all_users() -> list[dict[str, Any]]:
    with driver.session() as session:
        result = session.run(
            """
            MATCH (u:User)
            OPTIONAL MATCH (u)-[b:BOOKED]->(:Event)
            RETURN u.name AS name, u.email AS email, u.phone AS phone,
                   coalesce(u.is_admin, false) AS is_admin,
                   count(b) AS booking_count
            ORDER BY u.name
            """
        )
        return [dict(record) for record in result]


@app.get("/admin/stats")
def get_admin_stats() -> dict[str, Any]:
    with driver.session() as session:
        stats = session.run(
            """
            MATCH (u:User)
            WITH count(u) AS users
            MATCH (e:Event)
            WITH users, count(e) AS events
            OPTIONAL MATCH (:User)-[b:BOOKED]->(:Event)
            RETURN users, events,
                   count(b) AS total_bookings,
                   sum(CASE WHEN b.status = 'CONFIRMED' THEN 1 ELSE 0 END) AS confirmed_bookings,
                   sum(CASE WHEN b.status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_bookings,
                   coalesce(sum(CASE WHEN b.status = 'CONFIRMED' THEN b.total_price ELSE 0 END), 0) AS confirmed_revenue
            """
        ).single()
        by_category_result = session.run(
            """
            MATCH (e:Event)-[:BELONGS_TO]->(c:Category)
            OPTIONAL MATCH (:User)-[b:BOOKED {status: 'CONFIRMED'}]->(e)
            RETURN c.name AS category, count(DISTINCT e) AS events,
                   coalesce(sum(size(b.seats)), 0) AS seats_booked
            ORDER BY category
            """
        )
        data = dict(stats)
        data["by_category"] = [dict(record) for record in by_category_result]
        return data
