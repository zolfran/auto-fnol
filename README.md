# Auto Claim &mdash; First Notice of Loss (FNOL)

A fully working web application for filing and managing **auto insurance First Notice of Loss** reports. Built with a Flask + SQLite backend and a dependency-free HTML/CSS/JS frontend.

## Features

- **Multi-step FNOL wizard** &mdash; collects policyholder, vehicle, incident, other-party, and damage information with client-side validation and a review step before submission.
- **Photo / document uploads** &mdash; attach images or PDFs of the damage; served back from the app.
- **Automatic claim number** generation (`FNOL-YYYY-NNNNNN`) and a success confirmation.
- **Claims dashboard** &mdash; searchable table of all submitted claims with status badges.
- **Claim detail view** &mdash; full record with the ability to update claim status (Submitted → Under Review → Approved / Denied / Closed).
- **Track a claim** &mdash; public lookup of a claim's status by claim number.
- **REST API** with a test suite (pytest).

## Tech stack

| Layer     | Technology                     |
|-----------|--------------------------------|
| Backend   | Python, Flask, Flask-CORS      |
| Storage   | SQLite (file-based, zero setup)|
| Frontend  | Vanilla HTML / CSS / JavaScript|
| Tests     | pytest                         |

## Getting started

```bash
# 1. Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
python run.py
```

Then open <http://localhost:5000>.

Set a custom port with `PORT=8080 python run.py`.

## Running tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## API reference

| Method | Endpoint                          | Description                              |
|--------|-----------------------------------|------------------------------------------|
| GET    | `/api/health`                     | Health check                             |
| POST   | `/api/claims`                     | Create a claim (JSON or multipart+photos)|
| GET    | `/api/claims`                     | List all claims                          |
| GET    | `/api/claims/<id>`                | Get one claim by id                      |
| GET    | `/api/claims/number/<claim_number>` | Look up a claim by claim number        |
| PATCH  | `/api/claims/<id>/status`         | Update claim status                      |

### Example: create a claim

```bash
curl -X POST http://localhost:5000/api/claims \
  -H "Content-Type: application/json" \
  -d '{
    "policy_number": "POL-123456",
    "first_name": "Jane",
    "last_name": "Doe",
    "incident_date": "2026-06-01",
    "incident_type": "Collision"
  }'
```

Required fields: `policy_number`, `first_name`, `last_name`, `incident_date`.

## Project structure

```
auto-fnol/
├── app/
│   ├── server.py        # Flask app factory + routes
│   ├── claims.py        # Business logic & validation
│   ├── db.py            # SQLite schema & connection
│   ├── static/          # Frontend (index.html, css, js)
│   └── uploads/         # Uploaded photos (gitignored)
├── tests/test_api.py
├── run.py               # Entry point
├── requirements.txt
└── README.md
```

## Notes

This is a demo application. For production use you would add authentication,
input rate-limiting, virus scanning of uploads, a managed database, and HTTPS.
