import logging
import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import dotenv_values
from flask import Flask, render_template
from flask_login import LoginManager
from flask_wtf.csrf import CSRFError, CSRFProtect
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix

from models import Analysis, User, db
from routes import web


def database_url(root):
    """Prefer deployment secrets. Only read the database setting from local files."""
    if "DATABASE_URL" in os.environ:
        return os.environ["DATABASE_URL"]
    for filename in (".env.local", ".env"):
        values = dotenv_values(root / filename, interpolate=False)
        if "DATABASE_URL" in values:
            return values["DATABASE_URL"]
    return None


def create_app(config=None):
    app = Flask(__name__)
    production = os.getenv("APP_ENV") == "production" or os.getenv("RENDER") == "true"
    uri = database_url(Path(app.root_path)) or "sqlite:///resume.sqlite3"
    if uri.startswith(("postgres://", "postgresql://")):
        uri = "postgresql+psycopg://" + uri.split("://", 1)[1]
    key = os.getenv("SECRET_KEY")
    if production and (
        len(key or "") < 32 or not uri.startswith("postgresql+psycopg://")
    ):
        raise RuntimeError(
            "Production requires a strong SECRET_KEY (32+ characters) and PostgreSQL DATABASE_URL."
        )
    app.config.update(
        SECRET_KEY=key or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=uri,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "hide_parameters": True},
        MAX_CONTENT_LENGTH=6 * 1024 * 1024,
        MAX_FORM_PARTS=12,
        MAX_FORM_MEMORY_SIZE=128 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=production,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    )
    if config:
        app.config.update(config)
    if production:
        # Gunicorn is behind the Render HTTPS proxy. Keep host and IP unmodified.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=0, x_proto=1)
    app.logger.setLevel(logging.INFO)
    db.init_app(app)
    login = LoginManager(app)
    login.login_view = "web.login"
    login.login_message = "Log in to continue."
    login.login_message_category = "notice"

    @login.user_loader
    def load_user(session_key):
        return db.session.scalar(db.select(User).filter_by(session_key=session_key))

    CSRFProtect(app)
    app.register_blueprint(web)

    @app.cli.command("init-db")
    def init_db():
        """Create missing tables for a fresh install, leaving existing rows intact."""
        db.create_all()

    if not production:
        with app.app_context():
            db.create_all()

    @app.after_request
    def headers(response):
        response.headers.update(
            {
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "same-origin",
                "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
            }
        )
        if not response.cache_control.public:
            response.headers["Cache-Control"] = "private, no-store"
        if production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    @app.get("/health")
    def health():
        try:
            db.session.execute(db.select(User.id).limit(1))
            db.session.execute(db.select(Analysis.id).limit(1))
        except SQLAlchemyError:
            app.logger.error("Database readiness check failed")
            return {"status": "unavailable"}, 503
        return {"status": "healthy"}

    @app.errorhandler(CSRFError)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(429)
    @app.errorhandler(500)
    def error_page(error):
        messages = {
            400: "This form has expired. Reload the page and try again.",
            404: "We couldn't find that page.",
            413: "Choose a resume no larger than 5 MB.",
            429: "Too many attempts. Wait a minute and try again.",
            500: "Something went wrong. Please try again.",
        }
        return render_template(
            "error.html", message=messages[error.code], code=error.code
        ), error.code

    return app


if __name__ == "__main__":
    create_app().run(port=int(os.getenv("PORT", "5000")))
