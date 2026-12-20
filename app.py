import os
import re
import sqlite3
import logging
from flask import Flask, render_template, request, redirect, session
from werkzeug.security import check_password_hash
from cryptography.fernet import Fernet
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect, CSRFError
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

load_dotenv()
SECRET_KEY = os.environ.get("SECRET_KEY")
DATA_KEY = os.environ.get("PORTAL_DATA_KEY")
if not SECRET_KEY or not DATA_KEY:
    raise SystemExit("Missing secrets: check your .env file")
box = Fernet(DATA_KEY)

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["PERMANENT_SESSION_LIFETIME"] = 1800
app.logger.setLevel(logging.INFO)

app.config["WTF_CSRF_ENABLED"] = os.environ.get("CSRF_PROTECTION") == "on"
csrf = CSRFProtect(app)

limiter = Limiter(get_remote_address, app=app, storage_uri="memory://")
limiter.enabled = os.environ.get("RATE_LIMIT") == "on"

SLOTS = ["09:00", "11:00", "13:00", "15:00"]


@app.after_request
def add_headers(response):
    if os.environ.get("SECURITY_HEADERS") == "on":
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "frame-ancestors 'none'; script-src 'self'"
    return response


@app.route("/")
def home():
    if "user" in session:
        return redirect("/bookings")
    return redirect("/login")


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():
    message = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        row = None
        if re.fullmatch(r"[a-z]{3,20}", username):
            db = sqlite3.connect("rooms.db")
            row = db.execute("SELECT password_hash, role FROM users WHERE username = ?", [username]).fetchone()
            db.close()
        if row and check_password_hash(row[0], password):
            session.clear()
            session["user"] = username
            session["role"] = row[1]
            session.permanent = True
            app.logger.info("Login OK: %s", username)
            return redirect("/bookings")
        app.logger.warning("Login failed")
        message = "Wrong username or password."
    return render_template("login.html", message=message)


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


@app.route("/bookings")
def bookings():
    if "user" not in session:
        return redirect("/login")
    db = sqlite3.connect("rooms.db")
    if session["role"] == "staff":
        rows = db.execute("SELECT id, username, room, day, slot, note FROM bookings").fetchall()
    else:
        rows = db.execute("SELECT id, username, room, day, slot, note FROM bookings WHERE username = ?", [session["user"]]).fetchall()
    db.close()
    items = []
    for r in rows:
        note = box.decrypt(r[5]).decode()
        items.append({"id": r[0], "user": r[1], "room": r[2], "day": r[3], "slot": r[4], "note": note})
    return render_template("bookings.html", items=items, user=session["user"], role=session["role"])


@app.route("/book", methods=["GET", "POST"])
def book():
    if "user" not in session:
        return redirect("/login")
    db = sqlite3.connect("rooms.db")
    rooms = [r[0] for r in db.execute("SELECT name FROM rooms").fetchall()]
    message = None
    if request.method == "POST":
        room = request.form.get("room", "")
        day = request.form.get("day", "")
        slot = request.form.get("slot", "")
        note = request.form.get("note", "")
        if room not in rooms:
            message = "Please choose a room from the list."
        elif not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
            message = "Date must look like 2026-12-28."
        elif slot not in SLOTS:
            message = "Please choose a time slot from the list."
        elif len(note) > 100:
            message = "Note must be 100 characters or less."
        else:
            taken = db.execute("SELECT id FROM bookings WHERE room = ? AND day = ? AND slot = ?", [room, day, slot]).fetchone()
            if taken:
                message = "This room is already booked at that time."
            else:
                db.execute("INSERT INTO bookings (username, room, day, slot, note) VALUES (?, ?, ?, ?, ?)",
                           [session["user"], room, day, slot, box.encrypt(note.encode())])
                db.commit()
                db.close()
                app.logger.info("Booking made by %s", session["user"])
                return redirect("/bookings")
    db.close()
    return render_template("book.html", rooms=rooms, slots=SLOTS, message=message)


@app.route("/cancel/<int:booking_id>", methods=["POST"])
def cancel(booking_id):
    if "user" not in session:
        return redirect("/login")
    db = sqlite3.connect("rooms.db")
    row = db.execute("SELECT username FROM bookings WHERE id = ?", [booking_id]).fetchone()
    if row is None:
        db.close()
        return "No such booking", 404
    if row[0] != session["user"] and session["role"] != "staff":
        db.close()
        app.logger.warning("DENIED: %s tried to cancel booking %s", session["user"], booking_id)
        return "Forbidden", 403
    db.execute("DELETE FROM bookings WHERE id = ?", [booking_id])
    db.commit()
    db.close()
    app.logger.info("Booking %s cancelled by %s", booking_id, session["user"])
    return redirect("/bookings")


@app.route("/rooms", methods=["GET", "POST"])
def rooms():
    if "user" not in session:
        return redirect("/login")
    if session["role"] != "staff":
        app.logger.warning("DENIED: %s asked for /rooms", session["user"])
        return "Forbidden", 403
    db = sqlite3.connect("rooms.db")
    message = None
    if request.method == "POST":
        name = request.form.get("name", "")
        if not re.fullmatch(r"[A-Za-z0-9 ]{2,30}", name):
            message = "Room name must be 2 to 30 letters, digits or spaces."
        elif db.execute("SELECT id FROM rooms WHERE name = ?", [name]).fetchone():
            message = "This room already exists."
        else:
            db.execute("INSERT INTO rooms (name) VALUES (?)", [name])
            db.commit()
            app.logger.info("Room added by %s", session["user"])
    rows = db.execute("SELECT id, name FROM rooms").fetchall()
    db.close()
    return render_template("rooms.html", rooms=rows, message=message)


@app.route("/rooms/delete/<int:room_id>", methods=["POST"])
def delete_room(room_id):
    if "user" not in session:
        return redirect("/login")
    if session["role"] != "staff":
        app.logger.warning("DENIED: %s tried to delete a room", session["user"])
        return "Forbidden", 403
    db = sqlite3.connect("rooms.db")
    db.execute("DELETE FROM rooms WHERE id = ?", [room_id])
    db.commit()
    db.close()
    app.logger.info("Room %s deleted by %s", room_id, session["user"])
    return redirect("/rooms")


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, message="Page not found."), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("error.html", code=500, message="Something went wrong."), 500


@app.errorhandler(429)
def too_many(e):
    app.logger.warning("Too many login attempts")
    return render_template("error.html", code=429, message="Too many attempts. Wait one minute."), 429


@app.errorhandler(CSRFError)
def csrf_error(e):
    app.logger.warning("CSRF blocked")
    return render_template("error.html", code=400, message="This form was not sent from our website."), 400


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5001)))