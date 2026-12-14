import re

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from limits import RateLimitItemPerMinute
from limits.storage import MemoryStorage
from limits.strategies import FixedWindowRateLimiter
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import defer

import sample
from analyzer import AnalysisError, analyze_resume
from models import Analysis, User, db
from report import make_report
from resume_parser import ResumeError, extract_resume_text
from skill_extractor import ROLES

web = Blueprint("web", __name__)
limiter = FixedWindowRateLimiter(MemoryStorage())


def throttle(count, key):
    if not current_app.testing and not limiter.hit(
        RateLimitItemPerMinute(count), request.endpoint, key
    ):
        abort(429)


def field(name):
    return request.form.get(name, "").replace("\x00", "").strip()


def start_session(user):
    session.clear()
    session.permanent = True
    login_user(user)
    return redirect(url_for("web.dashboard"))


@web.get("/")
def index():
    return render_template("index.html", result=sample.example())


@web.get("/sample")
def preview():
    return render_template(
        "results.html", result=sample.example(), role=sample.ROLE, example=sample
    )


def password_valid(password):
    return 10 <= len(password) <= 128 and bool(password.strip())


@web.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("web.dashboard"))
    if request.method == "POST":
        throttle(12, request.remote_addr)
        name, email, password = (
            field("name"),
            field("email").lower(),
            request.form.get("password", ""),
        )
        if not 1 <= len(name) <= 80:
            flash("Enter your name, up to 80 characters.", "error")
        elif len(email) > 254 or not re.fullmatch(
            r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", email
        ):
            flash("Enter a valid email address.", "error")
        elif not password_valid(password):
            flash("Use a password of 10 to 128 characters.", "error")
        else:
            user = User(email=email, name=name)
            user.set_password(password)
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("An account already uses this email. Try logging in.", "error")
            else:
                return start_session(user)
    return render_template("auth.html", registering=True)


@web.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("web.dashboard"))
    if request.method == "POST":
        email = field("email").lower()[:255]
        throttle(8, email)
        throttle(40, request.remote_addr)
        password = request.form.get("password", "")
        user = db.session.scalar(db.select(User).filter_by(email=email))
        if user and len(password) <= 128 and user.verify_password(password):
            return start_session(user)
        flash("Incorrect email or password.", "error")
    return render_template("auth.html", registering=False)


@web.post("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect(url_for("web.index"))


@web.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        throttle(8, current_user.id)
        name = field("name")
        new = request.form.get("new_password", "")
        if not 1 <= len(name) <= 80:
            flash("Enter your name, up to 80 characters.", "error")
        elif new and not password_valid(new):
            flash("Use a password of 10 to 128 characters.", "error")
        elif new and not current_user.verify_password(
            request.form.get("current_password", "")
        ):
            flash("Check your current password.", "error")
        else:
            current_user.name = name
            if new:
                current_user.set_password(new)
                session.clear()
                login_user(current_user)
                session.permanent = True
            db.session.commit()
            flash("Profile saved.", "notice")
            return redirect(url_for("web.profile"))
    return render_template("profile.html")


def history_query():
    return (
        db.select(Analysis)
        .filter_by(user_id=current_user.id)
        .options(defer(Analysis.result))
        .order_by(Analysis.id.desc())
    )


@web.get("/dashboard")
@login_required
def dashboard():
    stats = db.session.execute(
        db.select(
            db.func.count(Analysis.id),
            db.func.avg(Analysis.score),
            db.func.max(Analysis.score),
        ).where(Analysis.user_id == current_user.id)
    ).one()
    return render_template(
        "dashboard.html",
        stats=stats,
        rows=db.session.scalars(history_query().limit(4)).all(),
    )


@web.get("/history")
@login_required
def history():
    pages = db.paginate(history_query(), per_page=12, max_per_page=12)
    return render_template("history.html", rows=pages.items, pages=pages)


@web.route("/analyze", methods=["GET", "POST"])
@login_required
def analyze():
    if request.method == "POST":
        throttle(10, current_user.id)
        files = request.files.getlist("resume")
        role, job = field("role"), field("job_description")
        try:
            if not 1 <= len(role) <= 100:
                raise AnalysisError("Enter a job title up to 100 characters.")
            if not 10 <= len(job) <= 15000:
                raise AnalysisError(
                    "Enter 10 to 15,000 characters from the job description."
                )
            if len(files) != 1:
                raise ResumeError("Choose exactly one resume.")
            file = files[0]
            text = extract_resume_text(file)
            result = analyze_resume(text, job)
        except (ResumeError, AnalysisError) as error:
            return render_template("analyze.html", roles=ROLES, error=str(error)), 400
        filename = (
            file.filename.replace("\\", "/").split("/")[-1].replace("\x00", "")[-180:]
        )
        record = Analysis(
            user_id=current_user.id,
            filename=filename,
            role=role,
            score=result["score"],
            result=result,
        )
        db.session.add(record)
        db.session.commit()
        current_app.logger.info("Analysis saved")
        return redirect(url_for("web.results", record_id=record.id), 303)
    return render_template("analyze.html", roles=ROLES)


def owned(record_id):
    return db.one_or_404(
        db.select(Analysis).filter_by(id=record_id, user_id=current_user.id)
    )


@web.get("/results/<int:record_id>")
@login_required
def results(record_id):
    record = owned(record_id)
    return render_template(
        "results.html", record=record, result=record.result, role=record.role
    )


@web.get("/results/<int:record_id>/report")
@login_required
def report(record_id):
    record = owned(record_id)
    return send_file(
        make_report(record, current_user.name),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"resume-report-{record_id}.pdf",
    )


@web.post("/results/<int:record_id>/delete")
@login_required
def delete(record_id):
    db.session.delete(owned(record_id))
    db.session.commit()
    flash("Analysis deleted.", "notice")
    return redirect(url_for("web.history"))
