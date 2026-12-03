"""Admin-only database initializer for Lost & Found Desk.

Ensures only the administrator account (admin@desk.edu / admin123) exists,
and optionally resets all non-admin data (users, items, chats, complaints, reviews).

Run directly:
    python seed.py
"""
from werkzeug.security import generate_password_hash

import db
from app import app


DEFAULT_ADMIN = {
    "name": "Campus Desk Admin",
    "email": "admin@desk.edu",
    "password": "admin123",
}


def ensure_admin_only(clear_other_data=False):
    with app.app_context():
        existing = db.query(
            "SELECT admin_id FROM admin WHERE email=%s",
            (DEFAULT_ADMIN["email"],),
            fetchone=True,
        )
        if not existing:
            db.execute(
                "INSERT INTO admin (name, email, password) VALUES (%s,%s,%s)",
                (
                    DEFAULT_ADMIN["name"],
                    DEFAULT_ADMIN["email"],
                    generate_password_hash(DEFAULT_ADMIN["password"]),
                ),
            )

        if clear_other_data:
            for table in ("reviews", "complaints", "chats", "lost_items", "found_items", "users"):
                db.execute(f"DELETE FROM {table}")

        return {
            "admin_email": DEFAULT_ADMIN["email"],
            "cleared_non_admin_data": clear_other_data,
        }


def seed_all():
    return ensure_admin_only(clear_other_data=False)


if __name__ == "__main__":
    print(ensure_admin_only(clear_other_data=True))
