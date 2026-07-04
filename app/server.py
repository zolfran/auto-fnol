"""Flask application factory and HTTP routes for the Auto FNOL app."""
import os
import uuid

from flask import Flask, jsonify, request, send_from_directory, abort
from flask_cors import CORS
from werkzeug.utils import secure_filename

from . import claims
from .db import init_db

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
UPLOAD_DIR = os.environ.get(
    "FNOL_UPLOAD_DIR", os.path.join(os.path.dirname(__file__), "uploads")
)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "pdf"}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB per request


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def create_app():
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
    CORS(app)

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    init_db()

    # ---- Frontend ----
    @app.route("/")
    def index():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.route("/static/<path:path>")
    def static_files(path):
        full = os.path.join(STATIC_DIR, path)
        if os.path.isfile(full):
            return send_from_directory(STATIC_DIR, path)
        abort(404)

    @app.route("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(UPLOAD_DIR, filename)

    # ---- API ----
    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.post("/api/claims")
    def create_claim():
        # Accept both JSON and multipart form (with photos).
        if request.content_type and request.content_type.startswith("application/json"):
            data = request.get_json(silent=True) or {}
            files = []
        else:
            data = request.form.to_dict()
            data["injuries"] = request.form.get("injuries", "0")
            data["vehicle_drivable"] = request.form.get("vehicle_drivable", "1")
            files = request.files.getlist("photos")

        try:
            claim = claims.create_claim(data)
        except claims.ValidationError as e:
            return jsonify({"error": "validation_failed", "details": e.errors}), 400

        for f in files:
            if f and f.filename and allowed_file(f.filename):
                original = secure_filename(f.filename)
                ext = original.rsplit(".", 1)[1].lower()
                stored = f"{uuid.uuid4().hex}.{ext}"
                f.save(os.path.join(UPLOAD_DIR, stored))
                claims.add_photo(claim["id"], stored, original)

        return jsonify(claims.get_claim(claim["id"])), 201

    @app.get("/api/claims")
    def list_claims():
        return jsonify(claims.list_claims())

    @app.get("/api/claims/<int:claim_id>")
    def get_claim(claim_id):
        claim = claims.get_claim(claim_id)
        if claim is None:
            return jsonify({"error": "not_found"}), 404
        return jsonify(claim)

    @app.get("/api/claims/number/<claim_number>")
    def get_claim_by_number(claim_number):
        claim = claims.get_claim_by_number(claim_number)
        if claim is None:
            return jsonify({"error": "not_found"}), 404
        return jsonify(claim)

    @app.patch("/api/claims/<int:claim_id>/status")
    def update_status(claim_id):
        data = request.get_json(silent=True) or {}
        status = data.get("status")
        try:
            claim = claims.update_status(claim_id, status)
        except claims.ValidationError as e:
            return jsonify({"error": "validation_failed", "details": e.errors}), 400
        if claim is None:
            return jsonify({"error": "not_found"}), 404
        return jsonify(claim)

    @app.errorhandler(413)
    def too_large(_e):
        return jsonify({"error": "file_too_large", "max_bytes": MAX_CONTENT_LENGTH}), 413

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
