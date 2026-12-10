
import os
import csv
import smtplib
import html
import uuid

from pathlib import Path
from datetime import date, timedelta
from email.message import EmailMessage
from sqlalchemy import func

from celery_app import celery
from extensions import db
from models import User, Trek, Booking


BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = BASE_DIR / "reports"


def send_email(to_email, subject, body, html_body=None, attachment=None):
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    sender = os.getenv("SMTP_FROM", smtp_user or "")

    if not all([smtp_host, smtp_user, smtp_password, sender, to_email]):
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = to_email
    message.set_content(body)

    if html_body:
        message.add_alternative(html_body, subtype="html")

    if attachment:
        with open(attachment, "rb") as file:
            message.add_attachment(
                file.read(),
                maintype="text",
                subtype="html",
                filename=Path(attachment).name
            )

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port) as server:
                server.login(smtp_user, smtp_password)
                server.send_message(message)
        else:
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                server.starttls()
                server.login(smtp_user, smtp_password)
                server.send_message(message)

        return True

    except Exception as error:
        print("Email sending failed:", error)
        return False


@celery.task(name="tasks.jobs.daily_reminders")
def daily_reminders():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    tomorrow = date.today() + timedelta(days=1)

    bookings = Booking.query.filter_by(status="booked").all()

    reminders = []
    emails_sent = 0

    for booking in bookings:
        trek = booking.trek
        trekker = booking.trekker

        if trek.trek_date == tomorrow:
            subject = "Reminder: Your upcoming trek"

            body = (
                f"Hello {trekker.name},\n\n"
                f"This is a reminder for your upcoming trek.\n"
                f"Trek: {trek.name}\n"
                f"Location: {trek.location}\n"
                f"Date: {trek.trek_date}\n"
                f"Description: {trek.description}\n\n"
                "Please be prepared for your trek."
            )

            sent = send_email(trekker.email, subject, body)

            if sent:
                emails_sent += 1

            reminders.append({
                "trekker": trekker.name,
                "email": trekker.email,
                "trek": trek.name,
                "date": str(trek.trek_date),
                "notification_sent": sent
            })

    filename = REPORT_DIR / "daily_reminders.csv"

    with open(filename, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "trekker",
                "email",
                "trek",
                "date",
                "notification_sent"
            ]
        )
        writer.writeheader()
        writer.writerows(reminders)

    return {
        "reminders_created": len(reminders),
        "emails_sent": emails_sent,
        "report": str(filename)
    }


@celery.task(name="tasks.jobs.monthly_report")
def monthly_report():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    today = date.today()

    first_day_this_month = today.replace(day=1)
    last_day_previous_month = first_day_this_month - timedelta(days=1)
    first_day_previous_month = last_day_previous_month.replace(day=1)

    conducted_treks = Trek.query.filter(
        Trek.status == "completed",
        Trek.trek_date >= first_day_previous_month,
        Trek.trek_date <= last_day_previous_month
    ).all()

    total_treks_conducted = len(conducted_treks)

    participants = db.session.query(
        func.count(func.distinct(Booking.trekker_id))
    ).join(
        Trek, Booking.trek_id == Trek.id
    ).filter(
        Booking.status == "booked",
        Trek.status == "completed",
        Trek.trek_date >= first_day_previous_month,
        Trek.trek_date <= last_day_previous_month
    ).scalar() or 0

    popular_treks = db.session.query(
        Trek.name,
        func.count(Booking.id).label("participants")
    ).join(
        Booking, Booking.trek_id == Trek.id
    ).filter(
        Booking.status == "booked",
        Trek.trek_date >= first_day_previous_month,
        Trek.trek_date <= last_day_previous_month
    ).group_by(
        Trek.id, Trek.name
    ).order_by(
        func.count(Booking.id).desc()
    ).limit(5).all()

    total_users = User.query.filter_by(role="trekker").count()

    popular_rows = ""

    for trek_name, count in popular_treks:
        popular_rows += (
            "<tr>"
            f"<td>{html.escape(trek_name)}</td>"
            f"<td>{count}</td>"
            "</tr>"
        )

    if not popular_rows:
        popular_rows = "<tr><td colspan='2'>No bookings</td></tr>"

    report_html = f"""
    <html>
    <head>
        <title>Monthly Trekking Activity Report</title>
    </head>
    <body>
        <h1>Monthly Trekking Activity Report</h1>
        <h3>
            {first_day_previous_month} to {last_day_previous_month}
        </h3>
        <h2>Summary</h2>
        <ul>
            <li>Total Trekker Accounts: {total_users}</li>
            <li>Treks Conducted: {total_treks_conducted}</li>
            <li>Users Participated: {participants}</li>
        </ul>
        <h2>Popular Treks</h2>
        <table border="1" cellpadding="8">
            <tr>
                <th>Trek Name</th>
                <th>Bookings</th>
            </tr>
            {popular_rows}
        </table>
    </body>
    </html>
    """

    filename = REPORT_DIR / "monthly_activity_report.html"

    with open(filename, "w", encoding="utf-8") as file:
        file.write(report_html)

    csv_filename = REPORT_DIR / "monthly_activity_report.csv"

    with open(csv_filename, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["Metric", "Value"])
        writer.writerow(["Trekker Accounts", total_users])
        writer.writerow(["Treks Conducted", total_treks_conducted])
        writer.writerow(["Users Participated", participants])
        writer.writerow([])
        writer.writerow(["Popular Trek", "Bookings"])

        for trek_name, count in popular_treks:
            writer.writerow([trek_name, count])

    admin = User.query.filter_by(role="admin").first()

    email_sent = False

    if admin:
        email_sent = send_email(
            admin.email,
            "Monthly Trekking Activity Report",
            "Please find your monthly trekking activity report attached.",
            html_body=report_html,
            attachment=str(filename)
        )

    return {
        "treks_conducted": total_treks_conducted,
        "users_participated": participants,
        "report": str(filename),
        "email_sent": email_sent
    }


@celery.task(name="tasks.jobs.export_booking_history")
def export_booking_history(trekker_id):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    bookings = Booking.query.filter_by(
        trekker_id=trekker_id
    ).order_by(
        Booking.booking_date.desc()
    ).all()

    filename = REPORT_DIR / (
        f"booking_history_{trekker_id}_{uuid.uuid4().hex}.csv"
    )

    with open(filename, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)

        writer.writerow([
            "User ID",
            "Trek Name",
            "Location",
            "Booking Status",
            "Trek Date",
            "Booking Date"
        ])

        for booking in bookings:
            writer.writerow([
                booking.trekker_id,
                booking.trek.name,
                booking.trek.location,
                booking.status,
                booking.trek.trek_date.isoformat() if booking.trek.trek_date else "",
                booking.booking_date.isoformat() if booking.booking_date else ""
            ])

    return {
        "file_path": str(filename),
        "filename": filename.name,
        "records": len(bookings)
    }
