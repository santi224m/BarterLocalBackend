"""
main.py — BarterLocal FastAPI backend
Run with: uvicorn main:app --reload --port 8000
"""

import hashlib
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from pydantic import BaseModel

# ── Config ────────────────────────────────────────────────────────────────────

DB_PATH    = "barterlocal.db"
SECRET_KEY = "barterlocal-demo-secret-key"   # change for production
ALGORITHM  = "HS256"
TOKEN_EXPIRE_HOURS = 24

app = FastAPI(title="BarterLocal API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer()

# ── DB Helpers ────────────────────────────────────────────────────────────────

@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


# ── Auth Helpers ──────────────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def create_token(user_id: str) -> str:
    expire = datetime.utcnow() + timedelta(hours=TOKEN_EXPIRE_HOURS)
    return jwt.encode({"sub": user_id, "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user_id(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        return user_id
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


# ── Pydantic Schemas ──────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    display_name: str
    email: str
    password: str

class LoginRequest(BaseModel):
    email: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    display_name: str

class UserOut(BaseModel):
    id: str
    display_name: str
    email: str

class ListingCreate(BaseModel):
    title: str
    description: str

class ListingOut(BaseModel):
    id: str
    owner_id: str
    owner_name: str
    title: str
    description: str
    status: str
    created_at: str

class TradeRequestCreate(BaseModel):
    offered_listing_id: str
    requested_listing_id: str

class TradeRequestOut(BaseModel):
    id: str
    from_user_id: str
    from_user_name: str
    to_user_id: str
    offered_listing_id: str
    offered_listing_title: str
    requested_listing_id: str
    requested_listing_title: str
    status: str
    created_at: str


# ── Auth Routes ───────────────────────────────────────────────────────────────

@app.post("/auth/register", response_model=TokenResponse, status_code=201)
def register(body: RegisterRequest):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE email = ?", (body.email,)
        ).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="Email already registered")

        user_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO users VALUES (?, ?, ?, ?, ?)",
            (user_id, body.display_name, body.email,
             hash_password(body.password), datetime.utcnow().isoformat())
        )
        conn.commit()
        return TokenResponse(
            access_token=create_token(user_id),
            user_id=user_id,
            display_name=body.display_name
        )


@app.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest):
    with get_db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?", (body.email,)
        ).fetchone()
        if not user or user["password_hash"] != hash_password(body.password):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        return TokenResponse(
            access_token=create_token(user["id"]),
            user_id=user["id"],
            display_name=user["display_name"]
        )


# ── User Routes ───────────────────────────────────────────────────────────────

@app.get("/users/me", response_model=UserOut)
def get_me(user_id: str = Depends(get_current_user_id)):
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return dict(user)


# ── Listing Routes ────────────────────────────────────────────────────────────

def row_to_listing(row) -> dict:
    return {
        "id":          row["id"],
        "owner_id":    row["owner_id"],
        "owner_name":  row["display_name"],
        "title":       row["title"],
        "description": row["description"],
        "status":      row["status"],
        "created_at":  row["created_at"],
    }


LISTINGS_QUERY = """
    SELECT l.*, u.display_name
    FROM listings l
    JOIN users u ON u.id = l.owner_id
"""


@app.get("/listings", response_model=List[ListingOut])
def get_listings():
    """Return all available listings (feed)."""
    with get_db() as conn:
        rows = conn.execute(
            LISTINGS_QUERY + " WHERE l.status = 'available' ORDER BY l.created_at DESC"
        ).fetchall()
        return [row_to_listing(r) for r in rows]


@app.get("/listings/mine", response_model=List[ListingOut])
def get_my_listings(user_id: str = Depends(get_current_user_id)):
    """Return all listings owned by the current user."""
    with get_db() as conn:
        rows = conn.execute(
            LISTINGS_QUERY + " WHERE l.owner_id = ? ORDER BY l.created_at DESC",
            (user_id,)
        ).fetchall()
        return [row_to_listing(r) for r in rows]


@app.get("/listings/{listing_id}", response_model=ListingOut)
def get_listing(listing_id: str):
    with get_db() as conn:
        row = conn.execute(
            LISTINGS_QUERY + " WHERE l.id = ?", (listing_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Listing not found")
        return row_to_listing(row)


@app.post("/listings", response_model=ListingOut, status_code=201)
def create_listing(body: ListingCreate, user_id: str = Depends(get_current_user_id)):
    with get_db() as conn:
        listing_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        conn.execute(
            "INSERT INTO listings VALUES (?, ?, ?, ?, 'available', ?)",
            (listing_id, user_id, body.title, body.description, now)
        )
        conn.commit()
        row = conn.execute(LISTINGS_QUERY + " WHERE l.id = ?", (listing_id,)).fetchone()
        return row_to_listing(row)


@app.delete("/listings/{listing_id}", status_code=204)
def delete_listing(listing_id: str, user_id: str = Depends(get_current_user_id)):
    with get_db() as conn:
        listing = conn.execute(
            "SELECT * FROM listings WHERE id = ?", (listing_id,)
        ).fetchone()
        if not listing:
            raise HTTPException(status_code=404, detail="Listing not found")
        if listing["owner_id"] != user_id:
            raise HTTPException(status_code=403, detail="Not your listing")

        # Cancel pending requests for this listing
        conn.execute("""
            UPDATE trade_requests SET status = 'declined'
            WHERE (offered_listing_id = ? OR requested_listing_id = ?)
            AND status = 'pending'
        """, (listing_id, listing_id))

        conn.execute("DELETE FROM listings WHERE id = ?", (listing_id,))
        conn.commit()


# ── Trade Request Routes ──────────────────────────────────────────────────────

def row_to_request(row) -> dict:
    return {
        "id":                      row["id"],
        "from_user_id":            row["from_user_id"],
        "from_user_name":          row["from_user_name"],
        "to_user_id":              row["to_user_id"],
        "offered_listing_id":      row["offered_listing_id"],
        "offered_listing_title":   row["offered_title"],
        "requested_listing_id":    row["requested_listing_id"],
        "requested_listing_title": row["requested_title"],
        "status":                  row["status"],
        "created_at":              row["created_at"],
    }


REQUESTS_QUERY = """
    SELECT
        tr.*,
        u.display_name  AS from_user_name,
        lo.title        AS offered_title,
        lr.title        AS requested_title
    FROM trade_requests tr
    JOIN users    u  ON u.id  = tr.from_user_id
    JOIN listings lo ON lo.id = tr.offered_listing_id
    JOIN listings lr ON lr.id = tr.requested_listing_id
"""


@app.get("/requests/incoming", response_model=List[TradeRequestOut])
def get_incoming_requests(user_id: str = Depends(get_current_user_id)):
    with get_db() as conn:
        rows = conn.execute(
            REQUESTS_QUERY + " WHERE tr.to_user_id = ? AND tr.status = 'pending' ORDER BY tr.created_at DESC",
            (user_id,)
        ).fetchall()
        return [row_to_request(r) for r in rows]


@app.get("/requests/sent", response_model=List[TradeRequestOut])
def get_sent_requests(user_id: str = Depends(get_current_user_id)):
    with get_db() as conn:
        rows = conn.execute(
            REQUESTS_QUERY + " WHERE tr.from_user_id = ? ORDER BY tr.created_at DESC",
            (user_id,)
        ).fetchall()
        return [row_to_request(r) for r in rows]


@app.post("/requests", response_model=TradeRequestOut, status_code=201)
def create_request(body: TradeRequestCreate, user_id: str = Depends(get_current_user_id)):
    with get_db() as conn:
        # Validate offered listing belongs to current user
        offered = conn.execute(
            "SELECT * FROM listings WHERE id = ?", (body.offered_listing_id,)
        ).fetchone()
        if not offered or offered["owner_id"] != user_id:
            raise HTTPException(status_code=400, detail="Invalid offered listing")
        if offered["status"] != "available":
            raise HTTPException(status_code=400, detail="Offered listing is not available")

        # Validate requested listing exists and is available
        requested = conn.execute(
            "SELECT * FROM listings WHERE id = ?", (body.requested_listing_id,)
        ).fetchone()
        if not requested or requested["status"] != "available":
            raise HTTPException(status_code=400, detail="Requested listing is not available")
        if requested["owner_id"] == user_id:
            raise HTTPException(status_code=400, detail="Cannot trade with yourself")

        # Prevent duplicate pending requests
        duplicate = conn.execute("""
            SELECT id FROM trade_requests
            WHERE from_user_id = ? AND offered_listing_id = ?
            AND requested_listing_id = ? AND status = 'pending'
        """, (user_id, body.offered_listing_id, body.requested_listing_id)).fetchone()
        if duplicate:
            raise HTTPException(status_code=400, detail="Trade request already pending")

        req_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        conn.execute(
            "INSERT INTO trade_requests VALUES (?, ?, ?, ?, ?, 'pending', ?)",
            (req_id, user_id, requested["owner_id"],
             body.offered_listing_id, body.requested_listing_id, now)
        )
        conn.commit()

        row = conn.execute(REQUESTS_QUERY + " WHERE tr.id = ?", (req_id,)).fetchone()
        return row_to_request(row)


@app.post("/requests/{request_id}/accept", response_model=TradeRequestOut)
def accept_request(request_id: str, user_id: str = Depends(get_current_user_id)):
    with get_db() as conn:
        req = conn.execute(
            "SELECT * FROM trade_requests WHERE id = ?", (request_id,)
        ).fetchone()
        if not req:
            raise HTTPException(status_code=404, detail="Request not found")
        if req["to_user_id"] != user_id:
            raise HTTPException(status_code=403, detail="Not your request to accept")
        if req["status"] != "pending":
            raise HTTPException(status_code=400, detail="Request is no longer pending")

        # Mark both listings as traded
        conn.execute(
            "UPDATE listings SET status = 'traded' WHERE id IN (?, ?)",
            (req["offered_listing_id"], req["requested_listing_id"])
        )
        # Accept this request
        conn.execute(
            "UPDATE trade_requests SET status = 'accepted' WHERE id = ?", (request_id,)
        )
        # Decline all other pending requests for the same listing
        conn.execute("""
            UPDATE trade_requests SET status = 'declined'
            WHERE requested_listing_id = ? AND id != ? AND status = 'pending'
        """, (req["requested_listing_id"], request_id))

        conn.commit()
        row = conn.execute(REQUESTS_QUERY + " WHERE tr.id = ?", (request_id,)).fetchone()
        return row_to_request(row)


@app.post("/requests/{request_id}/decline", response_model=TradeRequestOut)
def decline_request(request_id: str, user_id: str = Depends(get_current_user_id)):
    with get_db() as conn:
        req = conn.execute(
            "SELECT * FROM trade_requests WHERE id = ?", (request_id,)
        ).fetchone()
        if not req:
            raise HTTPException(status_code=404, detail="Request not found")
        if req["to_user_id"] != user_id:
            raise HTTPException(status_code=403, detail="Not your request to decline")
        if req["status"] != "pending":
            raise HTTPException(status_code=400, detail="Request is no longer pending")

        conn.execute(
            "UPDATE trade_requests SET status = 'declined' WHERE id = ?", (request_id,)
        )
        conn.commit()
        row = conn.execute(REQUESTS_QUERY + " WHERE tr.id = ?", (request_id,)).fetchone()
        return row_to_request(row)


# ── Health Check ──────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "app": "BarterLocal", "version": "1.0.0"}
