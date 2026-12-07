
import csv
import io
import json
from flask import Blueprint, jsonify, Response
from sqlalchemy import func
from extensions import db, redis_client
from models import User, Trek, Booking
from routes.auth import role_required

reports_bp = Blueprint("reports", __name__, url_prefix="/api/admin")

@reports_bp.route("/reports", methods=["GET"])
@role_required("admin")
def reports():
    try:
        cached = redis_client.get("admin_reports")
        if cached:
            return jsonify(json.loads(cached))
    except Exception:
        pass

    total_users = User.query.filter_by(role="trekker").count()
    total_staff = User.query.filter_by(role="staff").count()
    total_treks = Trek.query.count()
    approved_treks = Trek.query.filter_by(is_approved=True).count()
    total_bookings = Booking.query.count()
    active_bookings = Booking.query.filter_by(status="booked").count()
    cancelled_bookings = Booking.query.filter_by(status="cancelled").count()

    revenue = db.session.query(
        func.sum(Trek.price)
    ).join(
        Booking, Booking.trek_id == Trek.id
    ).filter(
        Booking.status == "booked"
    ).scalar() or 0

    result = {
        "total_users": total_users,
        "total_staff": total_staff,
        "total_treks": total_treks,
        "approved_treks": approved_treks,
        "total_bookings": total_bookings,
        "active_bookings": active_bookings,
        "cancelled_bookings": cancelled_bookings,
        "revenue": float(revenue)
    }

    try:
        redis_client.setex("admin_reports", 60, json.dumps(result))
    except Exception:
        pass

    return jsonify(result)

@reports_bp.route("/export", methods=["GET"])
@role_required("admin")
def export_bookings():
    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Booking ID",
        "Trekker",
        "Email",
        "Trek",
        "Location",
        "Trek Date",
        "Booking Date",
        "Status"
    ])

    bookings = Booking.query.order_by(
        Booking.booking_date.desc()
    ).all()

    for booking in bookings:
        writer.writerow([
            booking.id,
            booking.trekker.name,
            booking.trekker.email,
            booking.trek.name,
            booking.trek.location,
            booking.trek.trek_date,
            booking.booking_date,
            booking.status
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=trek_bookings.csv"
        }
    )
