import sqlite3
import hashlib
import uuid
import os
from datetime import datetime

DB_PATH = "barterlocal.db"


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def init_db():
    if os.path.exists(DB_PATH):
        print(f"{DB_PATH} already exists. Delete it first to re-initialize.")
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # ── Schema ────────────────────────────────────────────────────────────────

    cur.executescript("""
        CREATE TABLE users (
            id          TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            email       TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at  TEXT NOT NULL
        );

        CREATE TABLE listings (
            id          TEXT PRIMARY KEY,
            owner_id    TEXT NOT NULL REFERENCES users(id),
            title       TEXT NOT NULL,
            description TEXT NOT NULL,
            status      TEXT NOT NULL DEFAULT 'available',
            created_at  TEXT NOT NULL
        );

        CREATE TABLE trade_requests (
            id                  TEXT PRIMARY KEY,
            from_user_id        TEXT NOT NULL REFERENCES users(id),
            to_user_id          TEXT NOT NULL REFERENCES users(id),
            offered_listing_id  TEXT NOT NULL REFERENCES listings(id),
            requested_listing_id TEXT NOT NULL REFERENCES listings(id),
            status              TEXT NOT NULL DEFAULT 'pending',
            created_at          TEXT NOT NULL
        );
    """)

    # ── Seed Users ────────────────────────────────────────────────────────────

    now = datetime.utcnow().isoformat()

    u1 = "00000000-0000-0000-0000-000000000001"
    u2 = "00000000-0000-0000-0000-000000000002"
    u3 = "00000000-0000-0000-0000-000000000003"
    u4 = "00000000-0000-0000-0000-000000000004"

    users = [
        (u1, "Alex Johnson", "alex@example.com",  hash_password("password1")),
        (u2, "Maria Garcia", "maria@example.com", hash_password("password2")),
        (u3, "James Lee",    "james@example.com", hash_password("password3")),
        (u4, "Sofia Patel",  "sofia@example.com", hash_password("password4")),
    ]
    cur.executemany(
        "INSERT INTO users VALUES (?, ?, ?, ?, ?)",
        [(uid, name, email, pw, now) for uid, name, email, pw in users]
    )

    # ── Seed Listings ─────────────────────────────────────────────────────────

    l1 = "10000000-0000-0000-0000-000000000001"
    l2 = "10000000-0000-0000-0000-000000000002"
    l3 = "10000000-0000-0000-0000-000000000003"
    l4 = "10000000-0000-0000-0000-000000000004"
    l5 = "10000000-0000-0000-0000-000000000005"
    l6 = "10000000-0000-0000-0000-000000000006"
    l7 = "10000000-0000-0000-0000-000000000007"
    l8 = "10000000-0000-0000-0000-000000000008"

    listings = [
        (l1, u1, "Vintage Record Player",   "Works perfectly. Comes with 10 vinyl records. Great for music lovers."),
        (l2, u1, "Standing Desk Lamp",      "Adjustable neck, LED bulb included. Moving and can't take it with me."),
        (l3, u2, "Acoustic Guitar",         "Yamaha F310, beginner-friendly. Minor scratches on body but plays great."),
        (l4, u2, "Bread Maker Machine",     "Used twice. Makes great loaves. Includes recipe booklet."),
        (l5, u3, "Mountain Bike",           "21-speed Schwinn, medium frame. Tires recently replaced. Needs a new home."),
        (l6, u3, "Coffee Table (Wood)",     "Solid oak, 48x24 inches. Small stain on one corner, easily covered."),
        (l7, u4, "DSLR Camera Bag",         "Fits most DSLR bodies + 2 lenses. Multiple pockets, padded interior."),
        (l8, u4, "Yoga Mat & Blocks",       "Non-slip mat plus two foam blocks. Barely used, great condition."),
    ]
    cur.executemany(
        "INSERT INTO listings VALUES (?, ?, ?, ?, 'available', ?)",
        [(lid, owner, title, desc, now) for lid, owner, title, desc in listings]
    )

    # ── Seed Trade Requests ───────────────────────────────────────────────────

    trade_requests = [
        (str(uuid.uuid4()), u2, u1, l3, l1, "pending",  now),  # Maria offers Guitar for Alex's Record Player
        (str(uuid.uuid4()), u3, u1, l5, l1, "pending",  now),  # James offers Bike for Alex's Record Player
    ]
    cur.executemany(
        "INSERT INTO trade_requests VALUES (?, ?, ?, ?, ?, ?, ?)",
        trade_requests
    )

    conn.commit()
    conn.close()
    print(f"Database initialized: {DB_PATH}")
    print("   - 4 users seeded")
    print("   - 8 listings seeded")
    print("   - 2 incoming trade requests seeded for Alex")
    print("\nUser credentials for testing:")
    print("   alex@example.com  / password1")
    print("   maria@example.com / password2")
    print("   james@example.com / password3")
    print("   sofia@example.com / password4")


if __name__ == "__main__":
    init_db()
