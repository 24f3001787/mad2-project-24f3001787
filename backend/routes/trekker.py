import json
from pathlib import Path

from flask import Blueprint, jsonify, request, session, send_file
from sqlalchemy import or_

from extensions import db, redis_client
from models import Trek, Booking
from routes.auth import role_required

trekker_bp = Blueprint("trekker", __name__, url_prefix="/api/trekker")

BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = BASE_DIR / "reports"


def invalidate_trek_cache():
    keys = redis_client.scan_iter("treks:approved:open:*")
    keys = list(keys)
    if keys:
        redis_client.delete(*keys)


@trekker_bp.route("/treks", methods=["GET"])
@role_required("trekker")
def browse_treks():
    location = request.args.get("location", "")
    difficulty = request.args.get("difficulty", "")
    duration = request.args.get("duration", "")
    search = request.args.get("search", "")

    cache_key = (
        f"treks:approved:open:{location}:{difficulty}:{duration}:{search}"
    )

    cached_treks = redis_client.get(cache_key)

    if cached_treks:
        return jsonify(json.loads(cached_treks)), 200

    query = Trek.query.filter_by(is_approved=True, status="open")

    if location:
        query = query.filter(Trek.location.ilike(f"%{location}%"))

    if difficulty:
        query = query.filter_by(difficulty=difficulty)

    if duration:
        try:
            query = query.filter_by(duration_days=int(duration))
        except ValueError:
            return jsonify({"error": "Invalid duration"}), 400

    if search:
        query = query.filter(
            or_(
                Trek.name.ilike(f"%{search}%"),
                Trek.location.ilike(f"%{search}%")
            )
        )

    treks = query.order_by(Trek.trek_date.asc()).all()

    result = [{
        "id": t.id,
        "name": t.name,
        "description": t.description,
        "location": t.location,
        "difficulty": t.difficulty,
        "duration_days": t.duration_days,
        "trek_date": t.trek_date.isoformat(),
        "available_slots": t.available_slots,
        "price": t.price
    } for t in treks]

    redis_client.setex(cache_key, 60, json.dumps(result))

    return jsonify(result), 200


@trekker_bp.route("/bookings", methods=["POST"])
@role_required("trekker")
def create_booking():
    data = request.get_json() or {}
    trek_id = data.get("trek_id")

    try:
        trek_id = int(trek_id)
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid trek ID"}), 400

    trek = db.session.get(Trek, trek_id)

    if not trek or not trek.is_approved or trek.status != "open":
        return jsonify({"error": "Trek is not available for booking"}), 404

    existing = Booking.query.filter_by(
        trek_id=trek.id,
        trekker_id=session["user_id"]
    ).first()

    if existing and existing.status == "booked":
        return jsonify({"error": "You have already booked this trek"}), 409

    if trek.available_slots <= 0:
        return jsonify({"error": "No slots available"}), 409

    if existing and existing.status == "cancelled":
        existing.status = "booked"
        trek.available_slots -= 1
        db.session.commit()
        invalidate_trek_cache()

        return jsonify({
            "message": "Trek booked again successfully",
            "booking_id": existing.id
        }), 200

    booking = Booking(
        trek_id=trek.id,
        trekker_id=session["user_id"]
    )

    trek.available_slots -= 1
    db.session.add(booking)
    db.session.commit()
    invalidate_trek_cache()

    return jsonify({
        "message": "Booking successful",
        "booking_id": booking.id
    }), 201


@trekker_bp.route("/bookings", methods=["GET"])
@role_required("trekker")
def my_bookings():
    bookings = Booking.query.filter_by(
        trekker_id=session["user_id"]
    ).order_by(
        Booking.booking_date.desc()
    ).all()

    return jsonify([{
        "id": b.id,
        "trek_id": b.trek_id,
        "trek_name": b.trek.name,
        "location": b.trek.location,
        "trek_date": b.trek.trek_date.isoformat(),
        "booking_date": b.booking_date.isoformat(),
        "status": b.status
    } for b in bookings]), 200


@trekker_bp.route("/bookings/<int:booking_id>/cancel", methods=["PUT"])
@role_required("trekker")
def cancel_booking(booking_id):
    booking = db.session.get(Booking, booking_id)

    if not booking or booking.trekker_id != session["user_id"]:
        return jsonify({"error": "Booking not found"}), 404

    if booking.status != "booked":
        return jsonify({"error": "Booking is already cancelled"}), 400

    if booking.trek.status in ["started", "completed"]:
        return jsonify({"error": "This trek can no longer be cancelled"}), 400

    booking.status = "cancelled"
    booking.trek.available_slots += 1
    db.session.commit()
    invalidate_trek_cache()

    return jsonify({"message": "Booking cancelled"}), 200


@trekker_bp.route("/bookings/export", methods=["POST"])
@role_required("trekker")
def start_booking_export():
    from tasks.jobs import export_booking_history

    trekker_id = session["user_id"]
    task = export_booking_history.delay(trekker_id)

    redis_client.setex(
        f"booking_export_owner:{task.id}",
        3600,
        str(trekker_id)
    )

    return jsonify({
        "message": "Booking history export started",
        "task_id": task.id,
        "status_url": f"/api/trekker/bookings/export/{task.id}"
    }), 202


@trekker_bp.route("/bookings/export/<task_id>", methods=["GET"])
@role_required("trekker")
def booking_export_status(task_id):
    from celery_app import celery

    owner_id = redis_client.get(f"booking_export_owner:{task_id}")

    if not owner_id or owner_id != str(session["user_id"]):
        return jsonify({"error": "Export not found"}), 404

    task = celery.AsyncResult(task_id)

    response = {
        "task_id": task_id,
        "status": task.state
    }

    if task.successful():
        result = task.result
        response["message"] = "Export completed"
        response["records"] = result.get("records", 0)
        response["download_url"] = (
            f"/api/trekker/bookings/export/{task_id}/download"
        )
    elif task.failed():
        response["message"] = "Export failed"
    else:
        response["message"] = "Export is being processed"

    return jsonify(response), 200


@trekker_bp.route("/bookings/export/<task_id>/download", methods=["GET"])
@role_required("trekker")
def download_booking_export(task_id):
    from celery_app import celery

    owner_id = redis_client.get(f"booking_export_owner:{task_id}")

    if not owner_id or owner_id != str(session["user_id"]):
        return jsonify({"error": "Export not found"}), 404

    task = celery.AsyncResult(task_id)

    if not task.successful():
        return jsonify({"error": "Export is not ready"}), 400

    result = task.result
    filename = result.get("filename", "")
    file_path = (REPORT_DIR / filename).resolve()

    if file_path.parent != REPORT_DIR.resolve() or not file_path.is_file():
        return jsonify({"error": "Export file not found"}), 404

    return send_file(
        file_path,
        as_attachment=True,
        download_name=filename,
        mimetype="text/csv"
    )
