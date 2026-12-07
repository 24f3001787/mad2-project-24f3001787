from flask import Flask, send_from_directory, jsonify
from pathlib import Path
from config import Config
from extensions import db
from models import User, Trek, Booking
from routes.auth import auth_bp
from routes.staff import staff_bp
from routes.trekker import trekker_bp
from routes.admin import admin_bp
from routes.reports import reports_bp
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(trekker_bp)
    app.register_blueprint(reports_bp)
    with app.app_context():
        db.create_all()
    @app.route("/")
    def home():
        return send_from_directory(FRONTEND_DIR, "index.html")
    @app.route("/src/<path:filename>")
    def frontend_files(filename):
        return send_from_directory(FRONTEND_DIR / "src", filename)
    @app.route("/api/health")
    def health():
        return jsonify({
            "message": "Trekking Management API is running!"
        })
    return app
app = create_app()
if __name__ == "__main__":
    app.run(debug=True)
