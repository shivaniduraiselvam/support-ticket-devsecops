import hashlib
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from typing import Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel

load_dotenv()
DEMO_PASSWORD = os.environ["DEMO_PASSWORD"]
EIGHT_HOURS = 8 * 60 * 60

app = FastAPI()


def hash_password(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5)


@contextmanager
def open_database():
    db = sqlite3.connect("tickets.db")
    db.row_factory = sqlite3.Row
    try:
        yield db
        db.commit()
    finally:
        db.close()


def set_up_database():
    with open_database() as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        count = db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        if count == 0:
            db.executemany(
                "INSERT INTO tickets (title, description, status) VALUES (?, ?, ?)",
                [
                    ("Card not working", "My card was declined at the store", "open"),
                    ("Cannot sign in", "The app says my password is wrong", "open"),
                    ("Wrong fee", "I was charged a fee twice", "closed"),
                ],
            )
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                salt BLOB NOT NULL,
                password_hash BLOB NOT NULL
            )
            """
        )
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                expires_at INTEGER NOT NULL
            )
            """
        )
        salt = secrets.token_bytes(16)
        db.execute(
            "INSERT OR REPLACE INTO users (username, salt, password_hash) VALUES (?, ?, ?)",
            ("alice", salt, hash_password(DEMO_PASSWORD, salt)),
        )


set_up_database()


class LoginDetails(BaseModel):
    username: str
    password: str


class NewTicket(BaseModel):
    title: str
    description: str


class TicketUpdate(BaseModel):
    status: Literal["open", "closed"]


def find_ticket(db, ticket_id):
    row = db.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return dict(row)


def signed_in_user(request: Request):
    token = request.cookies.get("session", "")
    with open_database() as db:
        row = db.execute(
            "SELECT username FROM sessions WHERE token = ? AND expires_at > ?",
            (token, int(time.time())),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Please sign in first")
    return row["username"]


@app.post("/login")
def login(details: LoginDetails, response: Response):
    with open_database() as db:
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (details.username,)
        ).fetchone()
        if user is None or not secrets.compare_digest(
            hash_password(details.password, user["salt"]), user["password_hash"]
        ):
            raise HTTPException(status_code=401, detail="Wrong username or password")
        token = secrets.token_urlsafe(32)
        db.execute(
            "INSERT INTO sessions (token, username, expires_at) VALUES (?, ?, ?)",
            (token, user["username"], int(time.time()) + EIGHT_HOURS),
        )
    response.set_cookie(
        "session", token, max_age=EIGHT_HOURS, httponly=True, secure=True, samesite="lax"
    )
    return {"message": f"Signed in as {user['username']}"}


@app.post("/logout")
def logout(request: Request, response: Response):
    with open_database() as db:
        db.execute(
            "DELETE FROM sessions WHERE token = ?", (request.cookies.get("session", ""),)
        )
    response.delete_cookie("session")
    return {"message": "Signed out"}


@app.get("/hello")
def say_hello():
    return {"message": "Hello from my support ticket app"}


@app.post("/tickets", status_code=201)
def create_ticket(new_ticket: NewTicket, username: str = Depends(signed_in_user)):
    with open_database() as db:
        result = db.execute(
            "INSERT INTO tickets (title, description, status) VALUES (?, ?, 'open')",
            (new_ticket.title, new_ticket.description),
        )
        return find_ticket(db, result.lastrowid)


@app.get("/tickets/{ticket_id}")
def view_ticket(ticket_id: int, username: str = Depends(signed_in_user)):
    with open_database() as db:
        return find_ticket(db, ticket_id)


@app.patch("/tickets/{ticket_id}")
def update_ticket(
    ticket_id: int, update: TicketUpdate, username: str = Depends(signed_in_user)
):
    with open_database() as db:
        db.execute(
            "UPDATE tickets SET status = ? WHERE id = ?", (update.status, ticket_id)
        )
        return find_ticket(db, ticket_id)