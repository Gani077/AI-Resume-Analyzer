import io
import re
import zipfile

import pdfplumber
import pytest
from docx import Document
from reportlab.pdfgen.canvas import Canvas

from app import create_app
from models import Analysis, User, db
from sample import JOB, RESUME

PASSWORD = "a-long-test-password"


@pytest.fixture
def app(monkeypatch):
    for variable in ("APP_ENV", "RENDER", "DATABASE_URL"):
        monkeypatch.delenv(variable, raising=False)
    return create_app(
        dict(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite://", WTF_CSRF_ENABLED=False)
    )


def register(client, email="sam@example.test"):
    return client.post(
        "/register", data={"name": "Sam", "email": email, "password": PASSWORD}
    )


def make_pdf(text=RESUME, encrypt=None):
    buf = io.BytesIO()
    doc = Canvas(buf, encrypt=encrypt)
    for i, line in enumerate(text.splitlines()):
        doc.drawString(25, 790 - i * 18, line)
    doc.showPage()
    doc.save()
    return buf.getvalue()


def make_word():
    buf = io.BytesIO()
    document = Document()
    document.sections[0].header.paragraphs[0].text = "sam@example.com"
    document.add_paragraph("Technical skills")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Python"
    table.cell(0, 1).text = "Flask"
    document.add_paragraph(
        "Projects\nWorked on <script>alert(1)</script> Python projects"
    )
    document.save(buf)
    return buf.getvalue()


def submit(c, data, filename="resume.pdf", job=JOB):
    return c.post(
        "/analyze",
        data={
            "role": "Developer",
            "resume": (io.BytesIO(data), filename),
            "job_description": job,
        },
    )


def test_signup_login_password_change(app):
    a, b = app.test_client(), app.test_client()
    for page in (
        "dashboard",
        "analyze",
        "profile",
        "history",
        "results/1",
        "results/1/report",
    ):
        assert "/login" in a.get("/" + page).location
    assert (
        b"valid email"
        in a.post("/register", data={"name": "A", "email": "invalid"}).data
    )
    assert register(a).status_code == 302
    assert b"already" in register(b, "SAM@example.test").data
    with app.app_context():
        assert db.session.scalar(db.select(User)).password_hash != PASSWORD
    assert (
        b"Incorrect"
        in b.post(
            "/login", data={"email": "sam@example.test", "password": "incorrect"}
        ).data
    )
    assert (
        b.post(
            "/login", data={"email": "sam@example.test", "password": PASSWORD}
        ).status_code
        == 302
    )
    assert (
        a.post(
            "/profile",
            data={
                "name": "Jo",
                "current_password": PASSWORD,
                "new_password": "New-Test-Password",
            },
        ).status_code
        == 302
    )
    assert b.get("/dashboard").status_code == 302
    assert b"Welcome, Jo" in a.get("/dashboard").data
    assert a.post("/logout").status_code == 302
    assert a.get("/history").status_code == 302
    assert (
        a.post(
            "/login",
            data={"email": "sam@example.test", "password": "New-Test-Password"},
        ).status_code
        == 302
    )


@pytest.mark.parametrize("name,factory", [("cv.pdf", make_pdf), ("cv.DOCX", make_word)])
def test_upload_and_private_reports(app, name, factory):
    a, b = app.test_client(), app.test_client()
    register(a)
    register(b, "another@example.test")
    response = submit(a, factory(), name)
    assert response.status_code == 303
    url = response.location
    page = a.get(url)
    assert page.status_code == 200 and b"Python" in page.data
    assert b"<script>alert" not in page.data
    assert name.encode() in a.get("/history").data
    assert name.encode() not in b.get("/history").data
    assert b.get(url).status_code == 404
    assert b.get(url + "/report").status_code == 404
    assert b.post(url + "/delete").status_code == 404
    report = a.get(url + "/report")
    assert report.mimetype == "application/pdf"
    assert "attachment" in report.headers["Content-Disposition"]
    with pdfplumber.open(io.BytesIO(report.data)) as pdf:
        text = "\n".join(p.extract_text() for p in pdf.pages)
    for term in (
        "ATS estimate",
        "Score breakdown",
        "Python",
        "Docker",
        "Recommendations",
        "Keyword coverage",
        "Resume sections",
    ):
        assert term in text
    with app.app_context():
        row = db.session.scalar(db.select(Analysis))
        assert "Python" in row.result["skills"]["matching"]
        assert row.result["sections"]["Contact"] != "Missing"
    assert a.post(url + "/delete").status_code == 302
    assert a.get(url).status_code == 404
    assert name.encode() not in a.get("/history").data


@pytest.mark.parametrize(
    "data,name,expected",
    [
        (b"not a resume", "test.exe", b"PDF or DOCX"),
        (b"", "test.pdf", b"empty"),
        (b"broken", "test.docx", b"Cannot read"),
        (b"%PDF-1.7\nbroken", "test.pdf", b"Cannot read"),
        (make_pdf(""), "empty.pdf", b"No readable"),
        (make_pdf(encrypt="secret"), "locked.pdf", b"encrypted"),
        (make_word(), "renamed.pdf", b"Cannot read"),
        (b"x" * (5242880 + 1), "large.pdf", b"5 MB"),
    ],
)
def test_invalid(app, data, name, expected):
    c = app.test_client()
    register(c)
    response = submit(c, data, name)
    assert response.status_code == 400 and expected in response.data
    with app.app_context():
        assert not db.session.scalar(db.select(Analysis))


def test_expanded_size_limit(app):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", "a" * (25 * 1024 * 1024))
    c = app.test_client()
    register(c)
    assert b"too complex" in submit(c, buf.getvalue(), "test.docx").data


def test_csrf_and_headers(app):
    app.config["WTF_CSRF_ENABLED"] = True
    c = app.test_client()
    assert register(c).status_code == 400
    response = c.get("/register")
    assert "no-store" in response.headers["Cache-Control"]
    assert response.headers["X-Frame-Options"] == "DENY"
    token = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)[1].decode()
    assert (
        c.post(
            "/register",
            data={
                "csrf_token": token,
                "name": "A",
                "email": "a@example.test",
                "password": PASSWORD,
            },
        ).status_code
        == 302
    )
    assert c.post("/logout").status_code == 400
    assert c.get("/health").json == {"status": "healthy"}


def test_production_requires_secrets_and_postgres(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        create_app()
    monkeypatch.setenv("SECRET_KEY", "s" * 48)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///test.db")
    with pytest.raises(RuntimeError):
        create_app()


def test_invalid_input_and_oversize_request(app):
    client = app.test_client()
    register(client)
    assert (
        b"exactly one"
        in client.post("/analyze", data={"role": "Dev", "job_description": JOB}).data
    )
    assert b"15,000" in submit(client, make_pdf(), job=" ").data
    assert submit(client, b"x" * (6 * 1024 * 1024)).status_code == 413
    assert client.get("/history?page=1000").status_code == 404


def test_neon_connection_precedence(tmp_path, monkeypatch):
    from app import database_url

    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert database_url(tmp_path) is None
    (tmp_path / ".env").write_text(
        'DATABASE_URL="postgres://example/db?sslmode=require"\n'
    )
    assert database_url(tmp_path) == "postgres://example/db?sslmode=require"
    (tmp_path / ".env.local").write_text("DATABASE_URL='postgresql://local/db'\n")
    assert database_url(tmp_path) == "postgresql://local/db"
    monkeypatch.setenv("DATABASE_URL", "postgresql://deployed/db")
    assert database_url(tmp_path) == "postgresql://deployed/db"


def test_neon_url_preserves_tls_without_connecting(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "s" * 48)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://example/db?sslmode=require&channel_binding=require",
    )
    with create_app().app_context():
        assert db.engine.url.drivername == "postgresql+psycopg"
        assert db.engine.url.query["sslmode"] == "require"
        assert db.engine.url.query["channel_binding"] == "require"


def test_database_probe_rolls_back(app):
    from verify_neon import verify_round_trip

    with app.app_context():
        verify_round_trip(db.engine)
        assert db.session.scalar(db.select(User)) is None
        assert db.session.scalar(db.select(Analysis)) is None
