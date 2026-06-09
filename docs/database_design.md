# CinemaTick Database Design Documentation

## 1. Project Overview

CinemaTick is a full-stack event ticket booking system. Users can register, log in, browse events, select seats, book tickets, view booking history, and cancel bookings. Admin users can create, update, delete events, view users, and manage bookings.

The project uses Neo4j because the domain is relationship-heavy. The most important business action is a user booking an event, which is naturally represented as a relationship with properties.

## 2. Tech Stack

- Frontend: Streamlit
- Backend: FastAPI
- Database: Neo4j graph database
- Local infrastructure: Docker Compose
- Optional email: SendGrid with QR-code ticket attachment

## 3. Graph Data Model

```text
(User)-[:BOOKED]->(Event)
(Event)-[:HELD_AT]->(Venue)
(Event)-[:BELONGS_TO]->(Category)
```

### User Node

Stores account information.

Properties:

- `name`
- `email`
- `phone`
- `password_hash` stores a PBKDF2-SHA256 password hash
- `is_admin`
- `created_at`

### Event Node

Stores event inventory and pricing information.

Properties:

- `name`
- `date`
- `time`
- `total_seats`
- `vip_price`
- `standard_price`
- `description`
- `created_at`
- `updated_at`

### Venue Node

Stores the physical event location.

Properties:

- `name`

### Category Node

Stores the event type.

Properties:

- `name`

### BOOKED Relationship

Represents a ticket purchase from one user to one event.

Properties:

- `booking_id`
- `seats`
- `seat_info`
- `total_price`
- `status`, either `CONFIRMED` or `CANCELLED`
- `booked_at`
- `cancelled_at`

## 4. Why Booking Is a Relationship

In a relational database, a booking would normally require a separate join table. In Neo4j, a booking is the relationship between a user and an event. This makes the model more readable and makes queries like “which users booked this event?” or “which events did this user book?” direct and easy.

## 5. Constraints

The project creates uniqueness constraints for stable demo behavior:

```cypher
CREATE CONSTRAINT user_email_unique IF NOT EXISTS FOR (u:User) REQUIRE u.email IS UNIQUE;
CREATE CONSTRAINT event_name_unique IF NOT EXISTS FOR (e:Event) REQUIRE e.name IS UNIQUE;
CREATE CONSTRAINT venue_name_unique IF NOT EXISTS FOR (v:Venue) REQUIRE v.name IS UNIQUE;
CREATE CONSTRAINT category_name_unique IF NOT EXISTS FOR (c:Category) REQUIRE c.name IS UNIQUE;
```

## 6. Main Queries Implemented

### Register User

```cypher
CREATE (u:User {name: $name, email: $email, phone: $phone, password_hash: $password_hash, is_admin: $is_admin})
```

### Browse Events With Available Seats

```cypher
MATCH (e:Event)-[:HELD_AT]->(v:Venue)
OPTIONAL MATCH (e)-[:BELONGS_TO]->(c:Category)
OPTIONAL MATCH (:User)-[b:BOOKED {status: 'CONFIRMED'}]->(e)
WITH e, v, c, coalesce(sum(size(b.seats)), 0) AS booked_count
RETURN e.name, e.total_seats - booked_count AS available_seats, v.name, c.name
```

### Book Seats

```cypher
MATCH (u:User {email: $user_email}), (e:Event {name: $event_name})
CREATE (u)-[:BOOKED {
  booking_id: $booking_id,
  seats: $seats,
  seat_info: $seat_info,
  total_price: $total_price,
  status: 'CONFIRMED',
  booked_at: $booked_at
}]->(e)
```

### Cancel Booking

```cypher
MATCH (:User)-[b:BOOKED {booking_id: $booking_id}]->(:Event)
SET b.status = 'CANCELLED', b.cancelled_at = $cancelled_at
```

Cancellation is implemented as a soft cancel instead of deleting the relationship. This preserves booking history and gives better auditability.

## 7. Business Rules

- A user cannot book zero seats.
- Seat IDs must be from A1 to F10.
- Rows A and B are VIP seats.
- Rows C through F are standard seats.
- A confirmed seat cannot be double-booked for the same event.
- Admins cannot reduce total event seats below the number of seats already booked.
- Events with active confirmed bookings cannot be deleted.
- Cancelled bookings do not block seats.

## 8. API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Check API and database health |
| POST | `/register` | Create user |
| POST | `/login` | Log in user |
| GET | `/events` | List events with category/search filters |
| GET | `/event/{event_name}` | Get single event details |
| POST | `/add-event` | Create event |
| POST | `/update-event` | Update event and its relationships |
| DELETE | `/event/{event_name}` | Delete event if no active bookings exist |
| POST | `/book` | Book selected seats |
| POST | `/cancel` | Cancel booking |
| GET | `/bookings/{user_email}` | View a user's bookings |
| GET | `/booked-seats/{event_name}` | View unavailable seats for an event |
| GET | `/categories` | List categories |
| GET | `/venues` | List venues |
| GET | `/users` | Admin user overview |
| GET | `/admin/stats` | Admin dashboard metrics |

## 9. Future Improvements

- Use OAuth or JWT-based authentication for production login sessions.
- Add JWT-based authentication and role-based authorization.
- Replace event name identifiers with generated event IDs.
- Add payment processing simulation.
- Add automated integration tests using a Neo4j test container.
- Deploy backend and frontend separately.
