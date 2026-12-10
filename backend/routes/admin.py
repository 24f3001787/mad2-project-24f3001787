
from flask import Blueprint, request, jsonify
from datetime import datetime
from extensions import db, redis_client
from models import User, Trek, Booking
from routes.auth import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def invalidate_trek_cache():
    keys = list(redis_client.scan_iter("treks:approved:open:*"))
    if keys:
        redis_client.delete(*keys)


@admin_bp.route("/treks", methods=["POST"])
@role_required("admin")
def add_trek():
    data = request.get_json() or {}
    required = ["name", "location", "difficulty", "duration_days", "trek_date", "max_participants"]
    if any(not data.get(field) for field in required):
        return jsonify({"error": "All required fields are required"}), 400
    try:
        trek_date = datetime.strptime(data["trek_date"], "%Y-%m-%d").date()
        duration = int(data["duration_days"])
        capacity = int(data["max_participants"])
        price = float(data.get("price", 0))
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid date or numeric value"}), 400
    if duration < 1 or capacity < 1 or price < 0:
        return jsonify({"error": "Invalid values"}), 400
    trek = Trek(
        name=data["name"].strip(),
        description=data.get("description", ""),
        location=data["location"].strip(),
        difficulty=data["difficulty"],
        duration_days=duration,
        trek_date=trek_date,
        max_participants=capacity,
        available_slots=capacity,
        price=price,
        is_approved=bool(data.get("is_approved", False)),
        status="closed"
    )
    db.session.add(trek)
    db.session.commit()
    invalidate_trek_cache()
    return jsonify({"message": "Trek added", "trek_id": trek.id}), 201


@admin_bp.route("/treks", methods=["GET"])
@role_required("admin")
def get_treks():
    treks = Trek.query.order_by(Trek.id.desc()).all()
    return jsonify([{
        "id": t.id,
        "name": t.name,
        "location": t.location,
        "difficulty": t.difficulty,
        "duration_days": t.duration_days,
        "trek_date": t.trek_date.isoformat(),
        "max_participants": t.max_participants,
        "available_slots": t.available_slots,
        "price": t.price,
        "is_approved": t.is_approved,
        "status": t.status,
        "assigned_staff_id": t.assigned_staff_id
    } for t in treks]), 200


@admin_bp.route("/treks/<int:trek_id>", methods=["PUT"])
@role_required("admin")
def update_trek(trek_id):
    trek = db.session.get(Trek, trek_id)
    if not trek:
        return jsonify({"error": "Trek not found"}), 404
    data = request.get_json() or {}
    for field in ["name", "description", "location", "difficulty", "is_approved"]:
        if field in data:
            setattr(trek, field, data[field])
    if "trek_date" in data:
        try:
            trek.trek_date = datetime.strptime(data["trek_date"], "%Y-%m-%d").date()
        except ValueError:
            return jsonify({"error": "Invalid trek date"}), 400
    if "duration_days" in data:
        trek.duration_days = int(data["duration_days"])
    if "max_participants" in data:
        capacity = int(data["max_participants"])
        booked = Booking.query.filter_by(trek_id=trek.id, status="booked").count()
        if capacity < booked:
            return jsonify({"error": "Capacity cannot be lower than current bookings"}), 400
        trek.max_participants = capacity
        trek.available_slots = capacity - booked
    if "price" in data:
        trek.price = float(data["price"])
    db.session.commit()
    invalidate_trek_cache()
    return jsonify({"message": "Trek updated"}), 200


@admin_bp.route("/staff", methods=["POST"])
@role_required("admin")
def create_staff():
    data = request.get_json() or {}
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    if not name or not email or not password:
        return jsonify({"error": "Name, email and password are required"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must contain at least 6 characters"}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already exists"}), 409
    staff = User(name=name, email=email, phone=data.get("phone"), role="staff")
    staff.set_password(password)
    db.session.add(staff)
    db.session.commit()
    return jsonify({"message": "Staff account created", "staff_id": staff.id}), 201


@admin_bp.route("/staff", methods=["GET"])
@role_required("admin")
def get_staff():
    staff = User.query.filter_by(role="staff").all()
    return jsonify([{
        "id": s.id,
        "name": s.name,
        "email": s.email,
        "phone": s.phone,
        "is_active": s.is_active,
        "is_blacklisted": s.is_blacklisted
    } for s in staff]), 200


@admin_bp.route("/treks/<int:trek_id>/assign/<int:staff_id>", methods=["PUT"])
@role_required("admin")
def assign_staff(trek_id, staff_id):
    trek = db.session.get(Trek, trek_id)
    if not trek:
        return jsonify({"error": "Trek not found"}), 404
    staff = User.query.filter_by(id=staff_id, role="staff").first()
    if not staff:
        return jsonify({"error": "Staff member not found"}), 404
    if not staff.is_active or staff.is_blacklisted:
        return jsonify({"error": "Cannot assign inactive or blacklisted staff"}), 400
    trek.assigned_staff_id = staff.id
    db.session.commit()
    invalidate_trek_cache()
    return jsonify({"message": "Staff assigned successfully"}), 200


@admin_bp.route("/users", methods=["GET"])
@role_required("admin")
def get_users():
    users = User.query.order_by(User.id.desc()).all()
    return jsonify([{
        "id": u.id,
        "name": u.name,
        "email": u.email,
        "role": u.role,
        "phone": u.phone,
        "is_active": u.is_active,
        "is_blacklisted": u.is_blacklisted
    } for u in users]), 200


@admin_bp.route("/users/<int:user_id>/status", methods=["PUT"])
@role_required("admin")
def update_user_status(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404
    if user.role == "admin":
        return jsonify({"error": "Admin account cannot be changed here"}), 400
    data = request.get_json() or {}
    if "is_active" in data:
        user.is_active = bool(data["is_active"])
    if "is_blacklisted" in data:
        user.is_blacklisted = bool(data["is_blacklisted"])
    if user.role == "staff" and (not user.is_active or user.is_blacklisted):
        Trek.query.filter_by(assigned_staff_id=user.id).update(
            {"assigned_staff_id": None},
            synchronize_session=False
        )
    db.session.commit()
    if user.role == "staff":
        invalidate_trek_cache()
    return jsonify({"message": "User status updated"}), 200


@admin_bp.route("/bookings", methods=["GET"])
@role_required("admin")
def get_bookings():
    bookings = Booking.query.order_by(Booking.booking_date.desc()).all()
    return jsonify([{
        "id": b.id,
        "trekker": b.trekker.name,
        "email": b.trekker.email,
        "trek": b.trek.name,
        "booking_date": b.booking_date.isoformat(),
        "status": b.status
    } for b in bookings]), 200
