import sqlite3
from contextlib import contextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()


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


set_up_database()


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


@app.get("/hello")
def say_hello():
    return {"message": "Hello from my support ticket app"}


@app.post("/tickets", status_code=201)
def create_ticket(new_ticket: NewTicket):
    with open_database() as db:
        result = db.execute(
            "INSERT INTO tickets (title, description, status) VALUES (?, ?, 'open')",
            (new_ticket.title, new_ticket.description),
        )
        return find_ticket(db, result.lastrowid)


@app.get("/tickets/{ticket_id}")
def view_ticket(ticket_id: int):
    with open_database() as db:
        return find_ticket(db, ticket_id)


@app.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: int, update: TicketUpdate):
    with open_database() as db:
        db.execute(
            "UPDATE tickets SET status = ? WHERE id = ?", (update.status, ticket_id)
        )
        return find_ticket(db, ticket_id)