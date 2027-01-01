import os
import secrets

import pytest

os.environ["DEMO_PASSWORD"] = secrets.token_hex()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    import main
    from fastapi.testclient import TestClient

    main.set_up_database()
    return TestClient(main.app, base_url="https://testserver")


def sign_in(client, username):
    details = {"username": username, "password": os.environ["DEMO_PASSWORD"]}
    assert client.post("/login", json=details).status_code == 200


def test_must_sign_in_to_see_tickets(client):
    assert client.get("/tickets").status_code == 401


def test_wrong_password_is_refused(client):
    details = {"username": "alice", "password": "wrong"}
    assert client.post("/login", json=details).status_code == 401


def test_customer_can_create_and_view_a_ticket(client):
    sign_in(client, "alice")
    new_ticket = {"title": "Lost card", "description": "Lost it on the bus"}
    created = client.post("/tickets", json=new_ticket)
    assert created.status_code == 201
    ticket_id = created.json()["id"]
    assert client.get(f"/tickets/{ticket_id}").json()["title"] == "Lost card"


def test_customer_cannot_see_another_customers_ticket(client):
    sign_in(client, "alice")
    assert client.get("/tickets/2").status_code == 404


def test_customer_cannot_close_a_ticket(client):
    sign_in(client, "alice")
    answer = client.patch("/tickets/1", json={"status": "closed"})
    assert answer.status_code == 403


def test_staff_can_close_a_ticket(client):
    sign_in(client, "sam")
    answer = client.patch("/tickets/1", json={"status": "closed"})
    assert answer.json()["status"] == "closed"


def test_silly_status_is_refused(client):
    sign_in(client, "sam")
    answer = client.patch("/tickets/1", json={"status": "banana"})
    assert answer.status_code == 422