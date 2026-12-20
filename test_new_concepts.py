import os
import re
from app import app, limiter
from test_app import fresh, login, count_bookings


def get_token(client, page):
    html = client.get(page).get_data(as_text=True)
    return re.search('name="csrf_token" value="(.*?)"', html).group(1)


def test_csrf_off_attack_works():
    client = fresh()
    login(client, "sara", "green-tiger-lake")
    client.post("/cancel/1")
    assert count_bookings(1) == 0


def test_csrf_on_attack_is_blocked():
    client = fresh()
    app.config["WTF_CSRF_ENABLED"] = True
    token = get_token(client, "/login")
    client.post("/login", data={"csrf_token": token, "username": "sara", "password": "green-tiger-lake"})
    r = client.post("/cancel/1")
    assert r.status_code == 400
    assert count_bookings(1) == 1


def test_csrf_on_real_form_still_works():
    client = fresh()
    app.config["WTF_CSRF_ENABLED"] = True
    token = get_token(client, "/login")
    client.post("/login", data={"csrf_token": token, "username": "sara", "password": "green-tiger-lake"})
    token = get_token(client, "/bookings")
    client.post("/cancel/1", data={"csrf_token": token})
    assert count_bookings(1) == 0


def test_headers_off_page_can_be_framed():
    client = fresh()
    os.environ["SECURITY_HEADERS"] = "off"
    r = client.get("/login")
    assert "X-Frame-Options" not in r.headers


def test_headers_on_page_cannot_be_framed():
    client = fresh()
    os.environ["SECURITY_HEADERS"] = "on"
    r = client.get("/login")
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]


def test_rate_limit_off_password_is_guessed():
    client = fresh()
    for guess in ["123456", "password", "qwerty", "letmein", "sara2026", "welcome1"]:
        login(client, "sara", guess)
    r = login(client, "sara", "green-tiger-lake")
    assert b"My bookings" in r.data


def test_rate_limit_on_sixth_try_is_blocked():
    client = fresh()
    limiter.enabled = True
    limiter.reset()
    for guess in ["123456", "password", "qwerty", "letmein", "sara2026"]:
        login(client, "sara", guess)
    r = login(client, "sara", "green-tiger-lake")
    assert r.status_code == 429
    limiter.reset()
