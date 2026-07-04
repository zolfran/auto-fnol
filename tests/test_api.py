import io
import os
import tempfile

import pytest

# Use isolated temp DB / uploads before importing the app.
_tmp = tempfile.mkdtemp()
os.environ["FNOL_DB_PATH"] = os.path.join(_tmp, "test.db")
os.environ["FNOL_UPLOAD_DIR"] = os.path.join(_tmp, "uploads")

from app.server import create_app  # noqa: E402


@pytest.fixture()
def client():
    app = create_app()
    app.config.update(TESTING=True)
    with app.test_client() as c:
        yield c


def _valid_payload():
    return {
        "policy_number": "POL-999",
        "first_name": "Jane",
        "last_name": "Doe",
        "email": "jane@example.com",
        "incident_date": "2026-06-01",
        "incident_type": "Collision",
        "injuries": "0",
        "vehicle_drivable": "1",
    }


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"


def test_create_and_fetch_claim(client):
    r = client.post("/api/claims", json=_valid_payload())
    assert r.status_code == 201
    data = r.get_json()
    assert data["claim_number"].startswith("FNOL-")
    assert data["status"] == "Submitted"
    assert data["first_name"] == "Jane"

    cid = data["id"]
    r2 = client.get(f"/api/claims/{cid}")
    assert r2.status_code == 200
    assert r2.get_json()["claim_number"] == data["claim_number"]

    # lookup by number
    r3 = client.get(f"/api/claims/number/{data['claim_number']}")
    assert r3.status_code == 200


def test_validation_error(client):
    r = client.post("/api/claims", json={"first_name": "NoPolicy"})
    assert r.status_code == 400
    body = r.get_json()
    assert body["error"] == "validation_failed"
    assert any("policy_number" in e for e in body["details"])


def test_invalid_email(client):
    payload = _valid_payload()
    payload["email"] = "not-an-email"
    r = client.post("/api/claims", json=payload)
    assert r.status_code == 400


def test_list_claims(client):
    client.post("/api/claims", json=_valid_payload())
    r = client.get("/api/claims")
    assert r.status_code == 200
    assert isinstance(r.get_json(), list)
    assert len(r.get_json()) >= 1


def test_update_status(client):
    r = client.post("/api/claims", json=_valid_payload())
    cid = r.get_json()["id"]
    r2 = client.patch(f"/api/claims/{cid}/status", json={"status": "Approved"})
    assert r2.status_code == 200
    assert r2.get_json()["status"] == "Approved"

    r3 = client.patch(f"/api/claims/{cid}/status", json={"status": "Bogus"})
    assert r3.status_code == 400


def test_create_with_photo(client):
    data = _valid_payload()
    data["photos"] = (io.BytesIO(b"fake-image-bytes"), "damage.png")
    r = client.post("/api/claims", data=data, content_type="multipart/form-data")
    assert r.status_code == 201
    body = r.get_json()
    assert len(body["photos"]) == 1
    assert body["photos"][0]["original_name"] == "damage.png"


def test_not_found(client):
    assert client.get("/api/claims/999999").status_code == 404
    assert client.get("/api/claims/number/NOPE").status_code == 404
