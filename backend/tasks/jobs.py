import os
import csv
from datetime import date, timedelta
from celery_app import celery
from models import User, Trek, Booking

@celery.task(name="tasks.jobs.daily_reminders")
def daily_reminders():
    tomorrow = date.today() + timedelta(days=1)
    bookings = Booking.query.filter_by(status="booked").all()
    reminders = []
    for booking in bookings:
        if booking.trek.trek_date == tomorrow:
            reminders.append({
                "trekker": booking.trekker.name,
                "email": booking.trekker.email,
                "trek": booking.trek.name,
                "date": str(booking.trek.trek_date)
            })
    os.makedirs("reports", exist_ok=True)
    with open("reports/daily_reminders.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=["trekker", "email", "trek", "date"])
        writer.writeheader()
        writer.writerows(reminders)
    return {"reminders_created": len(reminders)}

@celery.task(name="tasks.jobs.monthly_report")
def monthly_report():
    total_users = User.query.filter_by(role="trekker").count()
    total_treks = Trek.query.count()
    total_bookings = Booking.query.count()
    active_bookings = Booking.query.filter_by(status="booked").count()
    cancelled_bookings = Booking.query.filter_by(status="cancelled").count()
    os.makedirs("reports", exist_ok=True)
    filename = "reports/monthly_activity_report.csv"
    with open(filename, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["Metric", "Value"])
        writer.writerow(["Trekker Accounts", total_users])
        writer.writerow(["Total Treks", total_treks])
        writer.writerow(["Total Bookings", total_bookings])
        writer.writerow(["Active Bookings", active_bookings])
        writer.writerow(["Cancelled Bookings", cancelled_bookings])
    return {"report": filename}