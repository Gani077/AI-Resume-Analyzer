"""Exercise the app's database models on Neon without retaining test records."""

import secrets
from pathlib import Path

from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app import create_app, database_url
from models import Analysis, User, db
from sample import ROLE, example


def verify_round_trip(engine):
    # Use a single transaction and never commit. A probe cannot leave a test account.
    with Session(engine) as session:
        nonce = secrets.token_hex(12)
        user = User(name="Connection check", email=f"{nonce}@example.invalid")
        user.set_password(secrets.token_hex(32))
        session.add(user)
        session.flush()
        result = example()
        row = Analysis(
            user_id=user.id,
            role=ROLE,
            filename="sample.pdf",
            score=result["score"],
            result=result,
        )
        session.add(row)
        session.flush()
        row_id = row.id
        session.expire_all()
        saved = session.get(Analysis, row_id)
        if saved.result != result or saved.user_id != user.id:
            raise RuntimeError("Saved analysis did not match the input.")
        session.rollback()


def main():
    raw = database_url(Path(__file__).resolve().parent)
    if not raw:
        raise SystemExit("Set DATABASE_URL using the Neon CLI before verifying.")
    url = make_url(raw)
    if not (url.host or "").endswith(".neon.tech") or url.query.get("sslmode") not in {
        "require",
        "verify-ca",
        "verify-full",
    }:
        raise SystemExit(
            "Expected an SSL-enabled Neon PostgreSQL URL. Check DATABASE_URL."
        )
    app = create_app()
    with app.app_context():
        db.create_all()
        verify_round_trip(db.engine)
    response = app.test_client().get("/health")
    if response.status_code != 200:
        raise SystemExit("Database health check failed.")
    print(
        "Neon PostgreSQL: user and analysis written, read back and rolled back. /health: 200"
    )


if __name__ == "__main__":
    main()
