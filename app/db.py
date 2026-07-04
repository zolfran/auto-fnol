"""SQLite persistence layer for the Auto FNOL application."""
import sqlite3
import os
from contextlib import contextmanager

DB_PATH = os.environ.get(
    "FNOL_DB_PATH",
    os.path.join(os.path.dirname(__file__), "fnol.db"),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_number TEXT UNIQUE NOT NULL,
    status TEXT NOT NULL DEFAULT 'Submitted',
    created_at TEXT NOT NULL,

    -- Policyholder / reporter
    policy_number TEXT NOT NULL,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email TEXT,
    phone TEXT,

    -- Vehicle
    vehicle_year TEXT,
    vehicle_make TEXT,
    vehicle_model TEXT,
    vehicle_plate TEXT,
    vehicle_vin TEXT,

    -- Incident
    incident_date TEXT NOT NULL,
    incident_time TEXT,
    incident_type TEXT,
    incident_location TEXT,
    incident_description TEXT,
    police_report_number TEXT,
    injuries INTEGER DEFAULT 0,

    -- Other party
    other_party_name TEXT,
    other_party_phone TEXT,
    other_party_insurer TEXT,
    other_party_policy TEXT,
    other_party_plate TEXT,

    -- Damage
    damage_severity TEXT,
    vehicle_drivable INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    original_name TEXT,
    FOREIGN KEY (claim_id) REFERENCES claims(id) ON DELETE CASCADE
);
"""


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def get_db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.executescript(SCHEMA)
