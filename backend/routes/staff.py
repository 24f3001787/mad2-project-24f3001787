
from flask import Blueprint, jsonify, request, session
from extensions import db, redis_client
from models import User, Trek, Booking
from routes.auth import role_required

staff_bp = Blueprint("staff", __name__, url_prefix="/api/staff")


def invalidate_trek_cache():
    keys = list(redis_client.scan_iter("treks:approved:open:*"))
    if keys:
        redis_client.delete(*keys)


@staff_bp.route("/treks", methods=["GET"])
@role_required("staff")
def assigned_treks():
    treks = Trek.query.filter_by(assigned_staff_id=session["user_id"]).all()
    return jsonify([{
        "id": t.id,
        "name": t.name,
        "location": t.location,
        "difficulty": t.difficulty,
        "duration_days": t.duration_days,
        "trek_date": t.trek_date.isoformat(),
        "max_participants": t.max_participants,
        "available_slots": t.available_slots,
        "status": t.status,
        "is_approved": t.is_approved
    } for t in treks]), 200


@staff_bp.route("/treks/<int:trek_id>/slots", methods=["PUT"])
@role_required("staff")
def update_slots(trek_id):
    trek = db.session.get(Trek, trek_id)

    if not trek or trek.assigned_staff_id != session["user_id"]:
        return jsonify({"error": "Assigned trek not found"}), 404

    data = request.get_json() or {}

    try:
        capacity = int(data.get("max_participants"))
    except (ValueError, TypeError):
        return jsonify({"error": "Valid max_participants is required"}), 400

    if capacity < 1:
        return jsonify({"error": "Maximum participants must be at least 1"}), 400

    booked = Booking.query.filter_by(
        trek_id=trek.id,
        status="booked"
    ).count()

    if capacity < booked:
        return jsonify({"error": "Capacity cannot be less than existing bookings"}), 400

    trek.max_participants = capacity
    trek.available_slots = capacity - booked

    db.session.commit()
    invalidate_trek_cache()

    return jsonify({
        "message": "Slots updated successfully",
        "max_participants": trek.max_participants,
        "available_slots": trek.available_slots
    }), 200


@staff_bp.route("/treks/<int:trek_id>/status", methods=["PUT"])
@role_required("staff")
def update_trek_status(trek_id):
    trek = db.session.get(Trek, trek_id)

    if not trek or trek.assigned_staff_id != session["user_id"]:
        return jsonify({"error": "Assigned trek not found"}), 404

    data = request.get_json() or {}
    status = data.get("status")

    if status not in ["open", "closed", "started", "completed"]:
        return jsonify({"error": "Invalid trek status"}), 400

    if status == "open":
        if trek.status == "completed":
            return jsonify({
                "error": "Completed treks cannot be reopened. Ask Admin to create a new trek."
            }), 400

        if trek.status == "started":
            return jsonify({
                "error": "Started treks cannot be reopened"
            }), 400

        if not trek.is_approved:
            return jsonify({
                "error": "Trek must be approved first"
            }), 400

        if trek.available_slots <= 0:
            return jsonify({
                "error": "No available slots"
            }), 400

    if status == "started" and trek.status != "open":
        return jsonify({
            "error": "Only open treks can be started"
        }), 400

    if status == "completed" and trek.status != "started":
        return jsonify({
            "error": "Only started treks can be completed"
        }), 400

    trek.status = status
    db.session.commit()
    invalidate_trek_cache()

    return jsonify({
        "message": "Trek status updated",
        "status": trek.status
    }), 200


@staff_bp.route("/treks/<int:trek_id>/participants", methods=["GET"])
@role_required("staff")
def participants(trek_id):
    trek = db.session.get(Trek, trek_id)

    if not trek or trek.assigned_staff_id != session["user_id"]:
        return jsonify({"error": "Assigned trek not found"}), 404

    bookings = Booking.query.filter_by(
        trek_id=trek_id,
        status="booked"
    ).all()

    return jsonify([{
        "booking_id": b.id,
        "name": b.trekker.name,
        "email": b.trekker.email,
        "phone": b.trekker.phone,
        "booking_date": b.booking_date.isoformat()
    } for b in bookings]), 200
