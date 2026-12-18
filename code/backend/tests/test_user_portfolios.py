"""Each user has their own paper portfolio (Task 4)."""

from __future__ import annotations

import uuid

from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def sign_up() -> dict:
    email = f"p-{uuid.uuid4().hex[:8]}@example.com"
    token = client.post(
        "/api/auth/register", json={"email": email, "password": "pw"}
    ).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_new_user_gets_own_empty_portfolio(real_auth):
    alice, bob = sign_up(), sign_up()
    a = client.get("/api/v1/portfolio/", headers=alice).json()
    b = client.get("/api/v1/portfolio/", headers=bob).json()
    assert a["id"] != b["id"]
    assert a["cash"] == a["totalValue"] == a["initialCapital"] == 100_000.0
    assert a["allocation"] == []
    assert client.get("/api/v1/portfolio/positions", headers=alice).json() == []
    # Same portfolio on the next request.
    assert client.get("/api/v1/portfolio/", headers=alice).json()["id"] == a["id"]


def test_other_users_data_is_not_reachable(real_auth):
    alice, bob = sign_up(), sign_up()
    a_id = client.get("/api/v1/portfolio/", headers=alice).json()["id"]
    assert client.get(f"/api/v1/portfolio/{a_id}", headers=alice).status_code == 200
    assert client.get(f"/api/v1/portfolio/{a_id}", headers=bob).status_code == 404
    risk = client.get(f"/api/v1/risk/metrics?portfolioId={a_id}", headers=bob)
    assert risk.status_code == 404
    # The seeded demo positions belong to the demo portfolio only.
    assert (
        client.get("/api/v1/portfolio/positions/pos-001", headers=bob).status_code
        == 404
    )
    closed = client.post("/api/v1/portfolio/positions/pos-001/close", headers=bob)
    assert closed.status_code == 404


def test_orders_are_per_user(real_auth):
    alice, bob = sign_up(), sign_up()
    order = client.post(
        "/api/v1/trading/orders",
        headers=alice,
        json={
            "ticker": "AAPL",
            "side": "BUY",
            "quantity": 1,
            "orderType": "LIMIT",
            "price": 1,
        },
    ).json()
    assert [
        o["id"] for o in client.get("/api/v1/trading/orders", headers=alice).json()
    ] == [order["id"]]
    assert client.get("/api/v1/trading/orders", headers=bob).json() == []
    assert (
        client.get(f"/api/v1/trading/orders/{order['id']}", headers=bob).status_code
        == 404
    )
    assert (
        client.delete(f"/api/v1/trading/orders/{order['id']}", headers=bob).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/trading/orders/{order['id']}", headers=alice
        ).status_code
        == 204
    )


def test_demo_user_sees_seeded_demo_portfolio(real_auth):
    token = client.post("/api/auth/demo").json()["token"]
    p = client.get(
        "/api/v1/portfolio/", headers={"Authorization": f"Bearer {token}"}
    ).json()
    assert p["id"] == "port-001"
    assert "demo" in p["name"].lower()
    assert p["priceSource"]
