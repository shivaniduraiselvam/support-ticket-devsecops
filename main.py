from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()

tickets = []


class NewTicket(BaseModel):
    title: str
    description: str


class TicketUpdate(BaseModel):
    status: Literal["open", "closed"]


@app.get("/hello")
def say_hello():
    return {"message": "Hello from my support ticket app"}


@app.post("/tickets", status_code=201)
def create_ticket(new_ticket: NewTicket):
    ticket = {
        "id": len(tickets) + 1,
        "title": new_ticket.title,
        "description": new_ticket.description,
        "status": "open",
    }
    tickets.append(ticket)
    return ticket


@app.get("/tickets/{ticket_id}")
def view_ticket(ticket_id: int):
    for ticket in tickets:
        if ticket["id"] == ticket_id:
            return ticket
    raise HTTPException(status_code=404, detail="Ticket not found")


@app.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: int, update: TicketUpdate):
    for ticket in tickets:
        if ticket["id"] == ticket_id:
            ticket["status"] = update.status
            return ticket
    raise HTTPException(status_code=404, detail="Ticket not found")