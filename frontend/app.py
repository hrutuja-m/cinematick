from __future__ import annotations

import json
from typing import Any

import requests
import streamlit as st

from config import API_BASE_URL

st.set_page_config(page_title="CinemaTick", page_icon="🎟️", layout="wide")

st.markdown(
    """
    <style>
    .stApp { background-color: #fff7f7; color: #250000; }
    .hero {
        background: linear-gradient(135deg, #8b0000, #2f0000);
        color: white; padding: 2.2rem; border-radius: 18px;
        margin-bottom: 1.5rem; text-align: center;
    }
    .metric-card { padding: 1rem; border-radius: 14px; background: #fff; border: 1px solid #ffd5d5; }
    .stButton > button { border-radius: 9px; background-color: #b00020; color: white; border: none; }
    .stButton > button:hover { background-color: #7f0015; color: white; }
    </style>
    """,
    unsafe_allow_html=True,
)


def api_request(method: str, path: str, **kwargs: Any) -> tuple[Any | None, str | None]:
    try:
        response = requests.request(method, f"{API_BASE_URL}{path}", timeout=20, **kwargs)
        if response.status_code >= 400:
            try:
                return None, response.json().get("detail", response.text)
            except ValueError:
                return None, response.text
        if response.text:
            return response.json(), None
        return {}, None
    except requests.RequestException as exc:
        return None, f"Cannot connect to backend at {API_BASE_URL}. Details: {exc}"


def login(email: str, password: str):
    return api_request("POST", "/login", data={"email": email, "password": password})


def register(name: str, email: str, phone: str, password: str, is_admin: bool):
    data, error = api_request(
        "POST",
        "/register",
        data={"name": name, "email": email, "phone": phone, "password": password, "is_admin": str(is_admin)},
    )
    return data is not None, error


def get_events(category: str | None = None, search: str | None = None):
    params = {}
    if category and category.lower() != "all":
        params["category"] = category
    if search:
        params["search"] = search
    data, _ = api_request("GET", "/events", params=params or None)
    return data or []


def get_categories():
    data, _ = api_request("GET", "/categories")
    return data or []


def get_booked_seats(event_name: str):
    data, _ = api_request("GET", f"/booked-seats/{event_name}")
    return data or []


def get_event_by_name(event_name: str):
    data, _ = api_request("GET", f"/event/{event_name}")
    return data


def book_event(user_email: str, event_name: str, seats: list[str]):
    data, error = api_request("POST", "/book", json={"user_email": user_email, "event_name": event_name, "seats": seats})
    return data or {"error": error}


def get_user_bookings(email: str):
    data, _ = api_request("GET", f"/bookings/{email}")
    return data or []


def cancel_booking(booking_id: str):
    data, error = api_request("POST", "/cancel", json={"booking_id": booking_id})
    return data or {"error": error}


def get_all_users():
    data, _ = api_request("GET", "/users")
    return data or []


def get_admin_stats():
    data, _ = api_request("GET", "/admin/stats")
    return data or {}


def delete_event(event_name: str):
    data, error = api_request("DELETE", f"/event/{event_name}")
    return data or {"error": error}


def init_session():
    defaults = {
        "user": None,
        "logged_in": False,
        "selected_category": "All",
        "view": "events",
        "search_text": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def hero():
    st.markdown(
        """
        <div class="hero">
            <h1>🎟️ CinemaTick</h1>
            <p>Event ticket booking system powered by FastAPI, Streamlit, and Neo4j graph relationships.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def show_login():
    st.subheader("Login")
    with st.form("login_form"):
        email = st.text_input("Email", value="user@cinematick.com")
        password = st.text_input("Password", type="password", value="user123")
        submitted = st.form_submit_button("Login", type="primary")
    if submitted:
        user, error = login(email, password)
        if user:
            st.session_state.user = user
            st.session_state.logged_in = True
            st.success(f"Welcome {user['name']}")
            st.rerun()
        else:
            st.error(error or "Invalid credentials")


def show_register():
    st.subheader("Register")
    with st.form("register_form"):
        name = st.text_input("Full Name")
        email = st.text_input("Email")
        phone = st.text_input("Phone")
        password = st.text_input("Password", type="password")
        is_admin = st.checkbox("Register as Admin")
        submitted = st.form_submit_button("Create Account")
    if submitted:
        success, error = register(name, email, phone, password, is_admin)
        if success:
            st.success("Registration successful. You can log in now.")
        else:
            st.error(error or "Registration failed")


def render_filters():
    categories = ["All"] + [cat for cat in get_categories() if cat.lower() != "all"]
    col1, col2, col3 = st.columns([2, 3, 1])
    with col1:
        st.session_state.selected_category = st.selectbox(
            "Category",
            sorted(set(categories), key=str.lower),
            index=0,
        )
    with col2:
        st.session_state.search_text = st.text_input("Search events, venues, or categories", value=st.session_state.search_text)
    with col3:
        st.write("")
        st.write("")
        if st.button("Refresh"):
            st.rerun()


def display_seat_selector(event_name: str):
    vip_rows = ["A", "B"]
    standard_rows = ["C", "D", "E", "F"]
    columns = range(1, 11)
    seat_key = f"selected_seats_{event_name}"
    st.session_state.setdefault(seat_key, [])

    booked = set(get_booked_seats(event_name))
    selected = st.session_state[seat_key]
    event = get_event_by_name(event_name)
    if not event:
        st.error("Event details unavailable.")
        return

    st.caption("Rows A–B are VIP. Rows C–F are Standard. Booked seats are disabled.")
    for row in vip_rows + standard_rows:
        st.markdown(f"**{'VIP' if row in vip_rows else 'Standard'} Row {row}**")
        seat_columns = st.columns(10)
        for index, col_num in enumerate(columns):
            seat_id = f"{row}{col_num}"
            is_selected = seat_id in selected
            label = f"✅ {seat_id}" if is_selected else f"🔲 {seat_id}"
            if seat_columns[index].button(label, key=f"{event_name}_{seat_id}", disabled=seat_id in booked):
                if is_selected:
                    selected.remove(seat_id)
                else:
                    selected.append(seat_id)
                st.rerun()

    if selected:
        vip_price = float(event.get("vip_price") or 0)
        standard_price = float(event.get("standard_price") or 0)
        vip_count = sum(1 for seat in selected if seat[:1] in vip_rows)
        standard_count = len(selected) - vip_count
        total = vip_count * vip_price + standard_count * standard_price

        st.success(f"Selected Seats: {', '.join(selected)}")
        st.info(
            f"VIP ({vip_count}) × ${vip_price:.2f} = ${vip_count * vip_price:.2f}\n\n"
            f"Standard ({standard_count}) × ${standard_price:.2f} = ${standard_count * standard_price:.2f}\n\n"
            f"Total: ${total:.2f}"
        )
        if st.button("Confirm Booking", key=f"confirm_{event_name}", type="primary"):
            result = book_event(st.session_state.user["email"], event_name, selected)
            if result.get("booking_id"):
                st.session_state[seat_key] = []
                st.balloons()
                st.success(f"Booking confirmed. ID: {result['booking_id']} | Total: ${result.get('total_price', total):.2f}")
                st.rerun()
            else:
                st.error(result.get("error", "Failed to book"))


def show_events():
    st.header("Browse Events")
    render_filters()
    events = get_events(st.session_state.selected_category, st.session_state.search_text)
    if not events:
        st.warning("No events found. Add sample data in Neo4j or create an event from Admin Panel.")
        return

    for event in events:
        with st.expander(f"{event['name']} — {event.get('category', 'Event')}", expanded=False):
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Venue", event["venue"])
            c2.metric("Date", f"{event['date']} {event['time']}")
            c3.metric("Available", int(event.get("seats") or 0))
            c4.metric("Booked", int(event.get("booked_seats") or 0))
            st.write(event.get("description") or "No description provided.")
            st.write(
                f"💰 VIP: ${float(event.get('vip_price') or 0):.2f} | "
                f"Standard: ${float(event.get('standard_price') or 0):.2f}"
            )
            display_seat_selector(event["name"])


def show_bookings():
    st.header("My Bookings")
    bookings = get_user_bookings(st.session_state.user["email"])
    if not bookings:
        st.info("You have not booked any events yet.")
        return

    for booking in bookings:
        status = booking.get("status", "CONFIRMED")
        icon = "✅" if status == "CONFIRMED" else "❌"
        seat_info = booking.get("seat_info", [])
        if isinstance(seat_info, str):
            try:
                seat_info = json.loads(seat_info)
            except json.JSONDecodeError:
                seat_info = []
        seats = [f"{seat['seat']} ({seat['type']})" for seat in seat_info] or booking.get("seats", [])
        with st.expander(f"{icon} {booking['event']} — Booking #{booking['booking_id']}"):
            st.write(f"**Venue:** {booking['venue']}")
            st.write(f"**Date:** {booking['date']} at {booking['time']}")
            st.write(f"**Seats:** {', '.join(seats)}")
            st.write(f"**Total Paid:** ${float(booking.get('total_price') or 0):.2f}")
            st.write(f"**Status:** {status.title()}")
            if status == "CONFIRMED" and st.button("Cancel Booking", key=f"cancel_{booking['booking_id']}"):
                result = cancel_booking(booking["booking_id"])
                if result.get("message"):
                    st.success("Booking cancelled.")
                    st.rerun()
                else:
                    st.error(result.get("error", "Cancellation failed"))


def show_admin_panel():
    if not st.session_state.user.get("is_admin"):
        st.warning("Access denied. Admins only.")
        return

    st.header("Admin Panel")
    stats = get_admin_stats()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Users", int(stats.get("users") or 0))
    c2.metric("Events", int(stats.get("events") or 0))
    c3.metric("Confirmed", int(stats.get("confirmed_bookings") or 0))
    c4.metric("Revenue", f"${float(stats.get('confirmed_revenue') or 0):.2f}")

    tab_add, tab_edit, tab_bookings, tab_users = st.tabs(["Add Event", "Edit/Delete Event", "Bookings", "Users"])

    with tab_add:
        with st.form("add_event_form"):
            name = st.text_input("Event Name")
            date = st.date_input("Date")
            time = st.time_input("Time")
            venue = st.text_input("Venue")
            category = st.text_input("Category")
            description = st.text_area("Description")
            total_seats = st.number_input("Total Seats", min_value=1, max_value=300, step=1, value=60)
            vip_price = st.number_input("VIP Seat Price", min_value=0.0, value=25.0)
            standard_price = st.number_input("Standard Seat Price", min_value=0.0, value=15.0)
            submitted = st.form_submit_button("Add Event", type="primary")
        if submitted:
            payload = {
                "name": name,
                "date": str(date),
                "time": time.strftime("%H:%M"),
                "venue": venue,
                "category": category,
                "description": description,
                "total_seats": total_seats,
                "vip_price": vip_price,
                "standard_price": standard_price,
            }
            data, error = api_request("POST", "/add-event", json=payload)
            st.success("Event added successfully.") if data else st.error(error or "Failed to add event")

    with tab_edit:
        events = get_events()
        if not events:
            st.info("No events available to edit.")
        else:
            selected_event = st.selectbox("Select Event", [event["name"] for event in events])
            current = next(event for event in events if event["name"] == selected_event)
            with st.form("edit_event_form"):
                new_name = st.text_input("Event Name", value=current["name"])
                new_date = st.text_input("Date", value=current["date"])
                new_time = st.text_input("Time", value=current["time"])
                new_venue = st.text_input("Venue", value=current["venue"])
                new_category = st.text_input("Category", value=current.get("category") or "")
                new_description = st.text_area("Description", value=current.get("description") or "")
                new_total_seats = st.number_input("Total Seats", value=int(current.get("total_seats") or current["seats"]), min_value=1, max_value=300)
                new_vip_price = st.number_input("VIP Price", value=float(current.get("vip_price") or 0), min_value=0.0)
                new_standard_price = st.number_input("Standard Price", value=float(current.get("standard_price") or 0), min_value=0.0)
                update_submitted = st.form_submit_button("Update Event")
            if update_submitted:
                payload = {
                    "original_name": selected_event,
                    "name": new_name,
                    "date": new_date,
                    "time": new_time,
                    "venue": new_venue,
                    "category": new_category,
                    "description": new_description,
                    "total_seats": new_total_seats,
                    "vip_price": new_vip_price,
                    "standard_price": new_standard_price,
                }
                data, error = api_request("POST", "/update-event", json=payload)
                st.success("Event updated.") if data else st.error(error or "Update failed")
            if st.button("Delete Event", key="delete_event_btn"):
                result = delete_event(selected_event)
                if result.get("message"):
                    st.success("Event deleted.")
                    st.rerun()
                else:
                    st.error(result.get("error", "Delete failed"))

    with tab_bookings:
        for user in get_all_users():
            bookings = get_user_bookings(user["email"])
            if not bookings:
                continue
            st.markdown(f"**{user['name']}** ({user['email']})")
            for booking in bookings:
                with st.expander(f"{booking['event']} — #{booking['booking_id']} — {booking.get('status', 'CONFIRMED')}"):
                    st.write(f"{booking['venue']}, {booking['date']} at {booking['time']}")
                    st.write(f"Seats: {', '.join(booking.get('seats', []))}")
                    st.write(f"Total: ${float(booking.get('total_price') or 0):.2f}")
                    if booking.get("status") == "CONFIRMED" and st.button("Cancel This Booking", key=f"admin_cancel_{booking['booking_id']}"):
                        result = cancel_booking(booking["booking_id"])
                        st.success("Cancelled.") if result.get("message") else st.error(result.get("error", "Failed"))
                        st.rerun()

    with tab_users:
        users = get_all_users()
        st.dataframe(users, use_container_width=True)


def main():
    init_session()
    hero()

    if not st.session_state.logged_in:
        left, right = st.columns(2)
        with left:
            show_login()
        with right:
            show_register()
        st.info("Demo accounts after seeding: admin@cinematick.com/admin123 and user@cinematick.com/user123")
        return

    st.sidebar.success(f"Logged in as: {st.session_state.user['name']}")
    nav_options = ["Home", "My Bookings", "Logout"]
    if st.session_state.user.get("is_admin"):
        nav_options.insert(0, "Admin Panel")
    nav = st.sidebar.radio("Navigation", nav_options)

    if nav == "Admin Panel":
        show_admin_panel()
    elif nav == "Home":
        show_events()
    elif nav == "My Bookings":
        show_bookings()
    elif nav == "Logout":
        st.session_state.clear()
        st.rerun()


if __name__ == "__main__":
    main()
