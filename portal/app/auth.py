import hashlib
import hmac
import secrets
import time

from .db import DEFAULT_SETTINGS, connect

ITERATIONS = 120_000
SESSION_DAYS = 7


def hash_password(password, salt_hex=None):
    salt_hex = salt_hex or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt_hex), ITERATIONS
    )
    return salt_hex, digest.hex()


def verify_password(password, salt_hex, expected_hex):
    _, digest = hash_password(password, salt_hex)
    return hmac.compare_digest(digest, expected_hex)


def create_user(email, name, password, plan="free"):
    salt, digest = hash_password(password)
    conn = connect()
    try:
        cur = conn.execute(
            "INSERT INTO users(email, name, password_hash, salt, plan, created_at) VALUES (?,?,?,?,?,?)",
            (email, name, digest, salt, plan, time.time()),
        )
        user_id = cur.lastrowid
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT INTO settings(user_id, key, value) VALUES (?,?,?)", (user_id, k, v)
            )
        conn.commit()
        return user_id
    except Exception:
        conn.close()
        raise
    finally:
        conn.close()


def authenticate(email, password):
    conn = connect()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    if row and verify_password(password, row["salt"], row["password_hash"]):
        return row
    return None


def create_session(user_id):
    token = secrets.token_urlsafe(32)
    expires = time.time() + SESSION_DAYS * 86400
    conn = connect()
    conn.execute(
        "INSERT INTO sessions(token, user_id, expires_at) VALUES (?,?,?)",
        (token, user_id, expires),
    )
    conn.commit()
    conn.close()
    return token, expires


def user_by_session(token):
    if not token:
        return None
    conn = connect()
    row = conn.execute(
        "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ? AND s.expires_at > ?",
        (token, time.time()),
    ).fetchone()
    conn.close()
    return row


def delete_session(token):
    conn = connect()
    conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    conn.commit()
    conn.close()


def user_settings(user_id):
    conn = connect()
    rows = conn.execute(
        "SELECT key, value FROM settings WHERE user_id = ?", (user_id,)
    ).fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


def set_setting(user_id, key, value):
    conn = connect()
    conn.execute(
        "INSERT INTO settings(user_id, key, value) VALUES (?,?,?) ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value",
        (user_id, key, value),
    )
    conn.commit()
    conn.close()
