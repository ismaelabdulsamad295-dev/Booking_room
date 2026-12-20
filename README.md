# Campus Study Room Booking

A Flask app where students log in, book a study room for a time slot, see only their
own bookings and cancel them. Staff can see all bookings and manage the room list.
Built with Python, Flask, Jinja, SQLite and pytest. All data is invented and we only
tested it on our own laptop (localhost).

## How to run it

```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

(On Windows: `python` instead of `python3`, `venv\Scripts\activate`, `copy` instead of `cp`.)

Make two keys and paste them into `.env`:

```
python3 -c "import secrets; print(secrets.token_hex(32))"
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

The first one goes after `SECRET_KEY=`, the second after `PORTAL_DATA_KEY=`.

Then make the database and start the app:

```
python3 init_db.py
python3 app.py
```

Open http://127.0.0.1:5001 (we use port 5001 because on a Mac port 5000 is used by AirPlay).

## Run with Docker

Build the image:

```
docker build -t myapp:v1 .
```

Run the container (the `.env` file gives the secret keys at run time):

```
docker run -p 5000:5000 --env-file .env myapp:v1
```

Then open http://localhost:5000 and log in.

The `.dockerignore` keeps `.env`, `.git` and `venv` out of the image. To check the image
has no secrets:

```
docker run --rm myapp:v1 ls -a
```

`.env` should not appear in the list.

## Test accounts

| Username | Password               | Role    |
|----------|------------------------|---------|
| sara     | green-tiger-lake       | student |
| omar     | blue-river-stone       | student |
| ahmed    | orange-moon-staff-2026 | staff   |

Booking 1 belongs to sara and booking 2 belongs to omar.

## Tests

```
pytest -q
```

Result: 21 passed. Note: the tests run `init_db.py` again, so they reset the data.

- `test_app.py`: the controls from our weeks (login, hashing, SQL injection, own data only,
  staff only pages, validation, encrypted note, escaping, error page, debug off).
- `test_new_concepts.py`: the three new concepts, each one OFF (attack works) and ON (attack blocked).

## Routes

| Route                    | Who                         |
|--------------------------|-----------------------------|
| `/login`                 | everyone                    |
| `/logout`                | logged in                   |
| `/bookings`              | student: own, staff: all    |
| `/book`                  | logged in                   |
| `/cancel/<id>`           | owner or staff              |
| `/rooms`                 | staff only                  |
| `/rooms/delete/<id>`     | staff only                  |

## Demo of the new concepts

Each new concept has a switch in `.env` (`on` or `off`). After changing it, stop the app
with Ctrl+C, run `python3 init_db.py` and `python3 app.py` again.

The attack pages need a second terminal:

```
cd attacks
python3 -m http.server 8000
```

Open the app at `http://127.0.0.1:5001` and the attack pages at `http://127.0.0.1:8000`
(both with 127.0.0.1, not localhost). Use Chrome.

1. CSRF (`CSRF_PROTECTION`): log in as sara, then open
   `http://127.0.0.1:8000/csrf_attack.html`.
   OFF: booking 1 is cancelled without sara clicking anything.
   ON: Error 400 and booking 1 is still there.

2. Security headers (`SECURITY_HEADERS`): log in as sara, then open
   `http://127.0.0.1:8000/clickjacking.html`.
   OFF: our bookings page is shown inside the attacker's page.
   ON: the browser refuses to show it.

3. Rate limiting (`RATE_LIMIT`): in a third terminal run `python3 attacks/brute_force.py`.
   OFF: it tries 12 passwords and finds sara's password.
   ON: after 5 tries the app answers 429 and the attack stops.