import secrets
from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.Text, nullable=False)
    session_key = db.Column(db.String(64), unique=True, nullable=False)

    def get_id(self):
        return self.session_key

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        self.session_key = secrets.token_hex(32)

    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)


class Analysis(db.Model):
    __tablename__ = "analyses"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("users.id"), nullable=False, index=True)
    created = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    filename = db.Column(db.String(180), nullable=False)
    role = db.Column(db.String(100), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    result = db.Column(db.JSON, nullable=False)
