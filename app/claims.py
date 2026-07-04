"""Business logic for creating and retrieving auto FNOL claims."""
import random
from datetime import datetime, timezone

from .db import get_db

# Fields accepted from the client, mapped to DB columns.
STRING_FIELDS = [
    "policy_number", "first_name", "last_name", "email", "phone",
    "vehicle_year", "vehicle_make", "vehicle_model", "vehicle_plate", "vehicle_vin",
    "incident_date", "incident_time", "incident_type", "incident_location",
    "incident_description", "police_report_number",
    "other_party_name", "other_party_phone", "other_party_insurer",
    "other_party_policy", "other_party_plate",
    "damage_severity",
]
BOOL_FIELDS = ["injuries", "vehicle_drivable"]

REQUIRED_FIELDS = [
    "policy_number", "first_name", "last_name", "incident_date",
]


class ValidationError(Exception):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(errors))


def validate(data):
    errors = []
    for field in REQUIRED_FIELDS:
        value = (data.get(field) or "").strip() if isinstance(data.get(field), str) else data.get(field)
        if not value:
            errors.append(f"{field} is required")
    email = (data.get("email") or "").strip()
    if email and ("@" not in email or "." not in email.split("@")[-1]):
        errors.append("email is not a valid address")
    if errors:
        raise ValidationError(errors)


def generate_claim_number():
    """Human-friendly, reasonably unique claim reference."""
    year = datetime.now(timezone.utc).year
    suffix = random.randint(0, 999999)
    return f"FNOL-{year}-{suffix:06d}"


def create_claim(data):
    validate(data)

    row = {f: (data.get(f) or "").strip() if isinstance(data.get(f), str) else data.get(f)
           for f in STRING_FIELDS}
    for f in BOOL_FIELDS:
        row[f] = 1 if str(data.get(f)).lower() in ("1", "true", "yes", "on") else 0

    row["created_at"] = datetime.now(timezone.utc).isoformat()
    row["status"] = "Submitted"

    columns = STRING_FIELDS + BOOL_FIELDS + ["created_at", "status", "claim_number"]

    with get_db() as conn:
        # Retry on the rare claim-number collision.
        for _ in range(5):
            claim_number = generate_claim_number()
            row["claim_number"] = claim_number
            placeholders = ", ".join("?" for _ in columns)
            try:
                cur = conn.execute(
                    f"INSERT INTO claims ({', '.join(columns)}) VALUES ({placeholders})",
                    [row[c] for c in columns],
                )
                claim_id = cur.lastrowid
                break
            except Exception:
                continue
        else:
            raise RuntimeError("Could not generate a unique claim number")

    return get_claim(claim_id)


def add_photo(claim_id, filename, original_name):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO photos (claim_id, filename, original_name) VALUES (?, ?, ?)",
            (claim_id, filename, original_name),
        )


def _serialize(claim_row, photo_rows):
    d = dict(claim_row)
    d["injuries"] = bool(d.get("injuries"))
    d["vehicle_drivable"] = bool(d.get("vehicle_drivable"))
    d["photos"] = [
        {"filename": p["filename"], "original_name": p["original_name"]}
        for p in photo_rows
    ]
    return d


def get_claim(claim_id):
    with get_db() as conn:
        claim = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
        if claim is None:
            return None
        photos = conn.execute("SELECT * FROM photos WHERE claim_id = ?", (claim_id,)).fetchall()
    return _serialize(claim, photos)


def get_claim_by_number(claim_number):
    with get_db() as conn:
        claim = conn.execute(
            "SELECT * FROM claims WHERE claim_number = ?", (claim_number,)
        ).fetchone()
        if claim is None:
            return None
        photos = conn.execute("SELECT * FROM photos WHERE claim_id = ?", (claim["id"],)).fetchall()
    return _serialize(claim, photos)


def list_claims():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM claims ORDER BY id DESC").fetchall()
        result = []
        for r in rows:
            photos = conn.execute(
                "SELECT * FROM photos WHERE claim_id = ?", (r["id"],)
            ).fetchall()
            result.append(_serialize(r, photos))
    return result


def update_status(claim_id, status):
    allowed = {"Submitted", "Under Review", "Approved", "Denied", "Closed"}
    if status not in allowed:
        raise ValidationError([f"status must be one of {sorted(allowed)}"])
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE claims SET status = ? WHERE id = ?", (status, claim_id)
        )
        if cur.rowcount == 0:
            return None
    return get_claim(claim_id)
