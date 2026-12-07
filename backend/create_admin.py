from getpass import getpass
from app import app
from extensions import db
from models import User

with app.app_context():
    email = input("Admin email: ").strip().lower()
    name = input("Admin name: ").strip()
    password = getpass("Admin password: ")
    if User.query.filter_by(email=email).first():
        print("This email already exists.")
    else:
        admin = User(name=name, email=email, role="admin")
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        print("Admin account created successfully.")
