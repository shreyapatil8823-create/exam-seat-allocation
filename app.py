"""Exam Seat Allocation System - Flask application entry point.

Run locally:   python app.py        (development server only - not for production)
"""
import logging
from datetime import date, datetime

from flask import Flask, g, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect

import auth
import db
from config import Config
from routes import register_blueprints
from validators import time_to_str

csrf = CSRFProtect()


def create_app(config_overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not app.config["SECRET_KEY_FROM_ENV"] and not app.config.get("TESTING"):
        app.logger.warning("SECRET_KEY not set in .env - using a temporary random key.")

    csrf.init_app(app)
    app.register_blueprint(auth.bp)
    register_blueprints(app)
    app.teardown_appcontext(db.close_db)

    @app.before_request
    def _load_user():
        g.user = None
        # Static files never need the database (avoids pool exhaustion on page load)
        if session.get("role") and request.endpoint != "static":
            auth.load_current_user()

    @app.context_processor
    def _inject_globals():
        return {"college_name": app.config["COLLEGE_NAME"], "today": date.today()}

    # ---------- Jinja filters ----------
    @app.template_filter("hhmm")
    def _hhmm(value):
        return time_to_str(value)

    @app.template_filter("time12")
    def _time12(value):
        s = time_to_str(value)
        if not s:
            return ""
        return datetime.strptime(s, "%H:%M").strftime("%I:%M %p").lstrip("0")

    @app.template_filter("dmy")
    def _dmy(value):
        if not value:
            return ""
        return value.strftime("%d %b %Y")

    @app.template_filter("weekday")
    def _weekday(value):
        return value.strftime("%A") if value else ""

    # ---------- Routes & errors ----------
    @app.route("/")
    def index():
        if session.get("role") == "admin":
            return redirect(url_for("dashboard.index"))
        if session.get("role") == "student":
            return redirect(url_for("portal.home"))
        return redirect(url_for("auth.login"))

    @app.errorhandler(403)
    def _forbidden(_e):
        return render_template("403.html"), 403

    @app.errorhandler(404)
    def _not_found(_e):
        return render_template("404.html"), 404

    @app.errorhandler(CSRFError)
    def _csrf_error(e):
        return render_template("403.html", reason="Your form session expired or the security "
                               "token was missing. Go back, refresh the page and try again."), 400

    @app.errorhandler(db.DatabaseUnavailable)
    def _db_down(e):
        app.logger.error("Database unavailable: %s", e)
        return render_template("500.html", reason="The database server could not be reached. "
                               "Check that MySQL is running and the .env settings are correct."), 503

    @app.errorhandler(500)
    def _server_error(_e):
        return render_template("500.html"), 500

    return app


app = create_app()

if __name__ == "__main__":
    # Flask's built-in server is for LOCAL DEVELOPMENT ONLY.
    app.run(host="127.0.0.1", port=5000, debug=app.config["DEBUG"])
