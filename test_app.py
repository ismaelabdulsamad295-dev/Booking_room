import sqlite3
from app import app, limiter
from init_db import make_db

app.config["TESTING"] = True


def fresh():
    make_db()
    app.config["WTF_CSRF_ENABLED"] = False
    limiter.enabled = False
    return app.test_client()


def login(client, username, password):
    return client.post("/login", data={"username": username, "password": password}, follow_redirects=True)


def count_bookings(booking_id):
    db = sqlite3.connect("rooms.db")
    n = db.execute("SELECT COUNT(*) FROM bookings WHERE id = ?", [booking_id]).fetchone()[0]
    db.close()
    return n


def test_correct_password_logs_in():
    client = fresh()
    r = login(client, "sara", "green-tiger-lake")
    assert b"THIS WILL FAIL" in r.data


def test_wrong_password_is_refused():
    client = fresh()
    r = login(client, "sara", "wrong-password")
    assert b"Wrong username or password." in r.data


def test_sql_injection_login_fails():
    client = fresh()
    r = login(client, "sara' --", "x")
    assert b"Wrong username or password." in r.data


def test_password_is_stored_hashed():
    fresh()
    db = sqlite3.connect("rooms.db")
    stored = db.execute("SELECT password_hash FROM users WHERE username = 'sara'").fetchone()[0]
    db.close()
    assert "green-tiger-lake" not in stored


def test_logout_ends_the_session():
    client = fresh()
    login(client, "sara", "green-tiger-lake")
    client.get("/logout")
    r = client.get("/bookings")
    assert r.status_code == 302


def test_student_sees_only_own_bookings():
    client = fresh()
    r = login(client, "sara", "green-tiger-lake")
    assert b"Exam revision" in r.data
    assert b"Group project" not in r.data


def test_staff_sees_all_bookings():
    client = fresh()
    r = login(client, "ahmed", "orange-moon-staff-2026")
    assert b"Exam revision" in r.data
    assert b"Group project" in r.data


def test_student_cannot_cancel_other_booking():
    client = fresh()
    login(client, "sara", "green-tiger-lake")
    r = client.post("/cancel/2")
    assert r.status_code == 403
    assert count_bookings(2) == 1


def test_student_can_cancel_own_booking():
    client = fresh()
    login(client, "sara", "green-tiger-lake")
    client.post("/cancel/1")
    assert count_bookings(1) == 0


def test_student_cannot_manage_rooms():
    client = fresh()
    login(client, "sara", "green-tiger-lake")
    r = client.get("/rooms")
    assert r.status_code == 403


def test_bad_date_and_slot_are_rejected():
    client = fresh()
    login(client, "sara", "green-tiger-lake")
    r = client.post("/book", data={"room": "Library Room A", "day": "tomorrow", "slot": "09:00", "note": ""})
    assert b"Date must look like" in r.data
    r = client.post("/book", data={"room": "Library Room A", "day": "2026-12-30", "slot": "03:00", "note": ""})
    assert b"Please choose a time slot" in r.data


def test_note_is_encrypted_in_database():
    fresh()
    db = sqlite3.connect("rooms.db")
    note = db.execute("SELECT note FROM bookings WHERE id = 1").fetchone()[0]
    db.close()
    assert b"Exam revision" not in note


def test_note_is_escaped_on_the_page():
    client = fresh()
    login(client, "sara", "green-tiger-lake")
    client.post("/book", data={"room": "Engineering 101", "day": "2026-12-30", "slot": "13:00",
                               "note": "<img src=x onerror=alert(1)>"})
    r = client.get("/bookings")
    assert b"<img" not in r.data
    assert b"&lt;img" in r.data


def test_error_page_and_debug_off():
    client = fresh()
    r = client.get("/no-such-page")
    assert r.status_code == 404
    assert b"Page not found." in r.data
    assert app.debug is False
