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


def test_buy_and_sell_move_cash_and_positions(real_auth):
    """Paper trading end to end, priced by the (synthetic, in tests) feed."""
    alice = sign_up()

    def order(side, qty):
        return client.post(
            "/api/v1/trading/orders",
            headers=alice,
            json={
                "ticker": "AAPL",
                "side": side,
                "quantity": qty,
                "orderType": "MARKET",
            },
        )

    bought = order("BUY", 10)
    assert bought.status_code == 201, bought.text
    fill = bought.json()["filledPrice"]
    p = client.get("/api/v1/portfolio/", headers=alice).json()
    assert p["cash"] == round(100_000 - 10 * fill, 2)
    positions = client.get("/api/v1/portfolio/positions", headers=alice).json()
    assert [(x["ticker"], x["quantity"]) for x in positions] == [("AAPL", 10)]

    assert order("SELL", 11).status_code == 400  # more than held
    assert order("SELL", 10).status_code == 201
    assert client.get("/api/v1/portfolio/positions", headers=alice).json() == []
    assert client.get("/api/v1/portfolio/", headers=alice).json()["cash"] < 100_000


def test_buy_beyond_cash_is_400(real_auth):
    resp = client.post(
        "/api/v1/trading/orders",
        headers=sign_up(),
        json={
            "ticker": "AAPL",
            "side": "BUY",
            "quantity": 1_000_000,
            "orderType": "MARKET",
        },
    )
    assert resp.status_code == 400
    assert "Not enough cash" in resp.json()["detail"]


def test_closing_a_position_credits_cash(real_auth):
    alice = sign_up()
    client.post(
        "/api/v1/trading/orders",
        headers=alice,
        json={"ticker": "MSFT", "side": "BUY", "quantity": 5, "orderType": "MARKET"},
    )
    pos = client.get("/api/v1/portfolio/positions", headers=alice).json()[0]
    before = client.get("/api/v1/portfolio/", headers=alice).json()["cash"]
    closed = client.post(
        f"/api/v1/portfolio/positions/{pos['id']}/close", headers=alice
    )
    assert closed.status_code == 200
    after = client.get("/api/v1/portfolio/", headers=alice).json()
    assert after["cash"] == round(before + 5 * pos["currentPrice"], 2)
    assert after["allocation"] == []


def test_demo_rejected_order_includes_reason(real_auth):
    token = client.post("/api/auth/demo").json()["token"]
    response = client.post(
        "/api/v1/trading/orders",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "ticker": "MSFT",
            "side": "SELL",
            "quantity": 999999,
            "orderType": "MARKET",
        },
    )
    assert response.status_code == 400
    assert "share" in response.json()["detail"].lower()


def test_private_strategy_and_run_history(real_auth):
    alice, bob = sign_up(), sign_up()
    base = "/api/v1/strategies/"
    payload = {
        "name": uuid.uuid4().hex,
        "description": "Trend",
        "type": "trend",
        "parameters": {"lookback": 0},
    }
    assert client.post(base, json=payload, headers=alice).status_code == 422
    payload["parameters"]["lookback"] = 20
    saved = client.post(base, json=payload, headers=alice)
    assert saved.status_code == 201
    sid = saved.json()["id"]
    assert client.get(base + sid, headers=bob).status_code == 404
    assert (
        client.patch(base + sid, json={"name": "other"}, headers=bob).status_code == 404
    )
    assert client.delete(base + sid, headers=bob).status_code == 404
    assert sid not in {s["id"] for s in client.get(base, headers=bob).json()}
    path = "/api/v1/backtest/"
    run = client.post(
        path,
        headers=alice,
        json={
            "strategyId": sid,
            "startDate": "2023-01-01",
            "endDate": "2023-12-31",
            "initialCapital": 10000,
        },
    )
    assert run.status_code == 201, run.text
    result = run.json()
    assert result["completedAt"]
    assert client.get(path + sid, headers=alice).json() == [result]
    assert client.get(path + sid, headers=bob).json() == []
    assert (
        client.get(base + "backtests/" + result["id"], headers=bob).status_code == 404
    )
    card = client.get(base + sid, headers=alice).json()
    assert card["latestRun"]["priceSource"] == result["priceSource"]
    assert card["latestRun"]["initialCapital"] == 10000
