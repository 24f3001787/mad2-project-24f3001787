
from datetime import datetime
from extensions import db
class Trek(db.Model):
    __tablename__ = "treks"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    location = db.Column(db.String(150), nullable=False)
    difficulty = db.Column(db.String(30), nullable=False)
    duration_days = db.Column(db.Integer, nullable=False)
    trek_date = db.Column(db.Date, nullable=False)
    max_participants = db.Column(db.Integer, nullable=False)
    available_slots = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, default=0)
    is_approved = db.Column(db.Boolean, default=False, nullable=False)
    status = db.Column(db.String(20), default="closed", nullable=False)
    assigned_staff_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id")
    )
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    assigned_staff = db.relationship(
        "User",
        back_populates="assigned_treks",
        foreign_keys=[assigned_staff_id]
    )
    bookings = db.relationship(
        "Booking",
        back_populates="trek"
    )
    def __repr__(self):
        return f"<Trek {self.name}>"
