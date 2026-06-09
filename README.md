# CinemaTick 🎟️

CinemaTick is a database design project for event ticket booking. It uses a **Streamlit frontend**, a **FastAPI backend**, and a **Neo4j graph database** to model users, events, venues, categories, and bookings.

This version is GitHub-ready, runnable locally, and cleaned for a portfolio/demo submission.

## Features

- User registration and login with PBKDF2-SHA256 password hashing
- Event browsing by category and search keyword
- VIP and standard seat selection
- Seat conflict prevention, so a confirmed seat cannot be double-booked
- Booking confirmation with total price calculation
- Optional QR-code email confirmation through SendGrid
- Booking history with confirmed/cancelled status
- Soft cancellation that keeps booking history
- Admin dashboard with users, events, bookings, and revenue metrics
- Admin event create, update, and delete workflows
- Neo4j constraints and seed data
- Docker Compose setup for local Neo4j

## Tech Stack

- Python
- Streamlit
- FastAPI
- Neo4j
- Pydantic
- Docker Compose
- SendGrid API, optional

## Project Structure

```text
cinematick/
├── backend/
│   ├── __init__.py
│   ├── app.py              # FastAPI backend and Neo4j queries
│   ├── config.py           # Environment-based backend config
│   └── email_utils.py      # Optional QR email helpers
├── frontend/
│   ├── __init__.py
│   ├── app.py              # Streamlit app
│   └── config.py           # Frontend API config
├── scripts/
│   └── seed_data.cypher    # Demo database data
├── docs/
│   └── database_design.md  # Schema and query documentation
├── docker-compose.yml      # Local Neo4j database
├── requirements.txt
├── .env.example
└── .gitignore
```

## Database Model

```text
(User)-[:BOOKED]->(Event)
(Event)-[:HELD_AT]->(Venue)
(Event)-[:BELONGS_TO]->(Category)
```

Booking details such as selected seats, seat type, total price, booking status, and booking timestamp are stored as properties on the `BOOKED` relationship.

## Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/cinematick.git
cd cinematick
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate      # macOS/Linux
# .venv\Scripts\activate     # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Default local values:

```env
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=change_this_password
API_BASE_URL=http://localhost:8000
```

Email is optional. Leave SendGrid values blank if you do not want emails during local testing.

### 5. Start Neo4j

```bash
docker compose up -d
```

Open Neo4j Browser:

```text
http://localhost:7474
```

Login:

```text
Username: neo4j
Password: change_this_password
```

### 6. Seed the database

In Neo4j Browser, paste and run the full script from:

```text
scripts/seed_data.cypher
```

### 7. Run the backend

```bash
uvicorn backend.app:app --reload --port 8000
```

FastAPI docs:

```text
http://localhost:8000/docs
```

### 8. Run the frontend

Open a second terminal:

```bash
streamlit run frontend/app.py
```

## Demo Accounts

After running the seed script:

```text
Admin email: admin@cinematick.com
Admin password: admin123

User email: user@cinematick.com
User password: user123
```

## Useful API Checks

Health check:

```bash
curl http://localhost:8000/health
```

List events:

```bash
curl http://localhost:8000/events
```

List categories:

```bash
curl http://localhost:8000/categories
```

## Security Notes

This is an academic/demo project. Before production use:

- Add JWT authentication.
- Restrict CORS origins.
- Use generated event IDs instead of event names in URLs.
- Never commit `.env` files or API keys.
- Rotate any API keys that were ever committed in older versions.

## GitHub Push Commands

```bash
git init
git add .
git commit -m "Complete CinemaTick database design project"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/cinematick.git
git push -u origin main
```

## Resume Bullet

Built CinemaTick, a full-stack event booking system using Streamlit, FastAPI, and Neo4j; designed a graph database model connecting users, events, venues, categories, and bookings, and implemented seat conflict prevention, VIP/standard pricing, booking cancellation, QR email support, and admin event management.
