
from datetime import datetime
from extensions import db
class Booking(db.Model):
    __tablename__ = "bookings"
    id = db.Column(db.Integer, primary_key=True)

    trekker_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    trek_id = db.Column(
        db.Integer,
        db.ForeignKey("treks.id"),
        nullable=False
    )

    booking_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default="booked", nullable=False)
    trekker = db.relationship(
        "User",
        back_populates="bookings"
    )
    trek = db.relationship(
        "Trek",
        back_populates="bookings"
    )
    __table_args__ = (
        db.UniqueConstraint(
            "trekker_id",
            "trek_id",
            name="unique_trekker_booking"
        ),
    )
    def __repr__(self):
        return f"<Booking {self.id}>"
