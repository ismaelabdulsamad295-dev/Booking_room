import os
import sqlite3
from werkzeug.security import generate_password_hash
from cryptography.fernet import Fernet
from dotenv import load_dotenv


def make_db():
    load_dotenv()
    box = Fernet(os.environ.get("PORTAL_DATA_KEY"))

    db = sqlite3.connect("rooms.db")
    db.execute("DROP TABLE IF EXISTS users")
    db.execute("DROP TABLE IF EXISTS rooms")
    db.execute("DROP TABLE IF EXISTS bookings")
    db.execute("CREATE TABLE users (username TEXT PRIMARY KEY, password_hash TEXT, role TEXT)")
    db.execute("CREATE TABLE rooms (id INTEGER PRIMARY KEY, name TEXT UNIQUE)")
    db.execute("CREATE TABLE bookings (id INTEGER PRIMARY KEY, username TEXT, room TEXT, day TEXT, slot TEXT, note BLOB)")

    users = [
        ("sara", generate_password_hash("green-tiger-lake"), "student"),
        ("omar", generate_password_hash("blue-river-stone"), "student"),
        ("ahmed", generate_password_hash("orange-moon-staff-2026"), "staff"),
    ]
    db.executemany("INSERT INTO users VALUES (?, ?, ?)", users)

    rooms = [("Library Room A",), ("Library Room B",), ("Engineering 101",)]
    db.executemany("INSERT INTO rooms (name) VALUES (?)", rooms)

    bookings = [
        ("sara", "Library Room A", "2026-12-28", "09:00", box.encrypt(b"Exam revision")),
        ("omar", "Library Room B", "2026-12-28", "11:00", box.encrypt(b"Group project")),
    ]
    db.executemany("INSERT INTO bookings (username, room, day, slot, note) VALUES (?, ?, ?, ?, ?)", bookings)

    db.commit()
    db.close()


if __name__ == "__main__":
    make_db()
    print("rooms.db is ready.")
