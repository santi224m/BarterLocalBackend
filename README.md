# BarterLocal — FastAPI Backend

Simple REST API backend for the BarterLocal iOS app. Uses FastAPI + SQLite, no external services needed.

## Setup

```bash
# 1. Create and activate a virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate        # macOS/Linux
# venv\Scripts\activate         # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Initialize the database (run ONCE)
python init_db.py

# 4. Start the server
uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`

Interactive docs at `http://localhost:8000/docs`

## Test Credentials (seeded by init_db.py)

| Email                | Password  |
|----------------------|-----------|
| alex@example.com     | password1 |
| maria@example.com    | password2 |
| james@example.com    | password3 |
| sofia@example.com    | password4 |

## Endpoints

### Auth
| Method | Path            | Description        | Auth required |
|--------|-----------------|--------------------|---------------|
| POST   | /auth/register  | Register new user  | No            |
| POST   | /auth/login     | Login, get token   | No            |

### Users
| Method | Path       | Description          | Auth required |
|--------|------------|----------------------|---------------|
| GET    | /users/me  | Get current user     | Yes           |

### Listings
| Method | Path                  | Description                   | Auth required |
|--------|-----------------------|-------------------------------|---------------|
| GET    | /listings             | Get all available listings    | No            |
| GET    | /listings/mine        | Get current user's listings   | Yes           |
| GET    | /listings/{id}        | Get single listing            | No            |
| POST   | /listings             | Create a listing              | Yes           |
| DELETE | /listings/{id}        | Delete your listing           | Yes           |

### Trade Requests
| Method | Path                        | Description              | Auth required |
|--------|-----------------------------|--------------------------|---------------|
| GET    | /requests/incoming          | Get incoming requests    | Yes           |
| GET    | /requests/sent              | Get sent requests        | Yes           |
| POST   | /requests                   | Send a trade request     | Yes           |
| POST   | /requests/{id}/accept       | Accept a request         | Yes           |
| POST   | /requests/{id}/decline      | Decline a request        | Yes           |

### Health
| Method | Path    | Description  |
|--------|---------|--------------|
| GET    | /health | Health check |

## Authentication

All protected endpoints require a Bearer token in the Authorization header:
```
Authorization: Bearer <token>
```
Tokens are returned by `/auth/login` and `/auth/register`.

## Re-seeding the database

To start fresh:
```bash
rm barterlocal.db
python init_db.py
```
