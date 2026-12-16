import hmac
import os
import re
import secrets
import sqlite3
from datetime import date, datetime, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("DATABASE_PATH", str(BASE_DIR / "west_bridge.db")))
HOSPITAL_EMAIL = "westbridgehospital@protonmail.com"
OPENING_HOURS = "24 hours a day, Monday to Saturday; closed Sunday"
SERVICES = ["Cardiology", "Orthopaedics", "Dermatology", "Diagnostics & Imaging", "Women's Health", "General Surgery", "Paediatrics", "Physiotherapy", "Health Screening", "Telehealth", "Other / not sure"]

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-development-key-change-before-deployment")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=64 * 1024,
)


def get_db():
    if "db" not in g:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(DB_PATH, timeout=10)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS appointment_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            service TEXT NOT NULL,
            preferred_date TEXT NOT NULL,
            message TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'New'
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS contact_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'New'
        )""")


@app.before_request
def protect_post_requests():
    if request.method == "POST" and request.endpoint != "bridget_api":
        supplied = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not expected or not supplied or not hmac.compare_digest(supplied, expected):
            abort(400, description="Your form session expired. Please go back, refresh the page and try again.")


@app.context_processor
def inject_common_values():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return {"csrf_token": session["csrf_token"], "hospital_email": HOSPITAL_EMAIL, "opening_hours": OPENING_HOURS}


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("admin_login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


@app.get("/")
def home():
    return render_template("index.html", title="West Bridge Hospital")


@app.post("/appointment-request")
def appointment_request():
    fields = {key: request.form.get(key, "").strip() for key in ["name", "email", "phone", "service", "date", "contactMethod", "message"]}
    if not all(fields[k] for k in ["name", "email", "phone", "service", "date"]):
        flash("Please complete your name, email, phone, service and preferred date.", "error")
        return redirect(url_for("home") + "#appointment")
    if fields["service"] not in SERVICES:
        flash("Please choose one of the listed services.", "error")
        return redirect(url_for("home") + "#appointment")
    if (len(fields["name"]) > 100 or len(fields["email"]) > 150 or len(fields["phone"]) > 40
            or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", fields["email"])):
        flash("Please enter valid contact details within the field limits.", "error")
        return redirect(url_for("home") + "#appointment")
    if fields["contactMethod"] not in {"Email", "Telephone"}:
        flash("Please choose a valid contact method.", "error")
        return redirect(url_for("home") + "#appointment")
    if len(fields["message"]) > 1000:
        flash("Please keep your message under 1,000 characters.", "error")
        return redirect(url_for("home") + "#appointment")
    try:
        preferred = date.fromisoformat(fields["date"])
    except ValueError:
        flash("Please choose a valid preferred date.", "error")
        return redirect(url_for("home") + "#appointment")
    if preferred < date.today():
        flash("The preferred date cannot be in the past.", "error")
        return redirect(url_for("home") + "#appointment")
    if preferred.weekday() == 6:
        flash("The hospital is closed on Sundays. Please choose Monday to Saturday.", "error")
        return redirect(url_for("home") + "#appointment")
    db = get_db()
    db.execute("""INSERT INTO appointment_requests
        (patient_name,email,phone,service,preferred_date,message,created_at)
        VALUES (?,?,?,?,?,?,?)""",
        (fields["name"], fields["email"], fields["phone"], fields["service"],
         fields["date"], ("Contact preference: " + fields["contactMethod"] + ". " + fields["message"]).strip(), datetime.now(timezone.utc).isoformat()))
    db.commit()
    flash("Your appointment request has been received. It is not confirmed until the hospital team contacts you.", "success")
    return redirect(url_for("home") + "#appointment")


@app.post("/contact-message")
def contact_message():
    fields = {key: request.form.get(key, "").strip() for key in ["name", "email", "subject", "message"]}
    if not all(fields.values()):
        flash("Please complete all contact form fields.", "error")
        return redirect(url_for("home") + "#contact")
    if len(fields["message"]) > 2000 or len(fields["name"]) > 100 or len(fields["email"]) > 150 or len(fields["subject"]) > 120:
        flash("Please check the field lengths and keep your message under 2,000 characters.", "error")
        return redirect(url_for("home") + "#contact")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", fields["email"]):
        flash("Please enter a valid email address.", "error")
        return redirect(url_for("home") + "#contact")
    db = get_db()
    db.execute("""INSERT INTO contact_messages (name,email,subject,message,created_at)
        VALUES (?,?,?,?,?)""",
        (fields["name"], fields["email"], fields["subject"], fields["message"], datetime.now(timezone.utc).isoformat()))
    db.commit()
    flash("Thank you. Your message has been saved for the website administrator to review.", "success")
    return redirect(url_for("home") + "#contact")


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("admin_logged_in"):
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        configured_user = os.environ.get("ADMIN_USERNAME", "")
        configured_password = os.environ.get("ADMIN_PASSWORD", "")
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if not configured_user or not configured_password:
            flash("Administrator access has not been configured. Set ADMIN_USERNAME and ADMIN_PASSWORD in the hosting environment.", "error")
        elif hmac.compare_digest(username, configured_user) and hmac.compare_digest(password, configured_password):
            session.clear()
            session["admin_logged_in"] = True
            session["csrf_token"] = secrets.token_urlsafe(32)
            flash("You are now signed in.", "success")
            return redirect(url_for("admin_dashboard"))
        else:
            flash("The username or password is incorrect.", "error")
    return render_template("admin_login.html", title="Administrator Login")


@app.get("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    appointments = db.execute("SELECT * FROM appointment_requests ORDER BY id DESC LIMIT 250").fetchall()
    messages = db.execute("SELECT * FROM contact_messages ORDER BY id DESC LIMIT 250").fetchall()
    return render_template("admin_dashboard.html", title="Admin Dashboard", appointments=appointments, messages=messages)


@app.post("/admin/appointment/<int:item_id>/status")
@admin_required
def update_appointment_status(item_id):
    status = request.form.get("status", "")
    if status not in {"New", "Contacted", "Confirmed", "Declined", "Completed"}:
        abort(400)
    db = get_db()
    db.execute("UPDATE appointment_requests SET status=? WHERE id=?", (status, item_id))
    db.commit()
    flash("Appointment request status updated.", "success")
    return redirect(url_for("admin_dashboard") + "#appointments")


@app.post("/admin/message/<int:item_id>/status")
@admin_required
def update_message_status(item_id):
    status = request.form.get("status", "")
    if status not in {"New", "Reviewed", "Replied"}:
        abort(400)
    db = get_db()
    db.execute("UPDATE contact_messages SET status=? WHERE id=?", (status, item_id))
    db.commit()
    flash("Contact enquiry status updated.", "success")
    return redirect(url_for("admin_dashboard") + "#messages")


@app.post("/admin/logout")
@admin_required
def admin_logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("admin_login"))


@app.post("/api/bridget")
def bridget_api():
    # JSON requests use a separate endpoint; they do not modify account or patient data.
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip()[:1000]
    if not message:
        return {"reply": "Please type a question."}
    low = message.lower()
    if any(term in low for term in ["chest pain", "can't breathe", "cannot breathe", "not breathing", "unconscious", "severe bleeding", "stroke", "face drooping", "slurred speech", "overdose"]):
        return {"reply": "This may be a medical emergency. Call 999 now or go to the nearest A&E. Do not wait for an online reply. Bridget cannot assess symptoms or provide emergency care."}
    if any(term in low for term in ["suicidal", "kill myself", "want to die", "self harm"]):
        return {"reply": "If you may act on thoughts of suicide or are in immediate danger, call 999 or go to A&E now. In the UK, you can also call NHS 111 and select the mental health option for urgent support. This chat is not monitored."}
    if any(term in low for term in ["opening", "hours", "open", "closed"]):
        return {"reply": "The stated general opening hours are 24 hours a day, Monday to Saturday. The hospital is closed on Sunday. Please confirm availability of a specific service before travelling."}
    if any(term in low for term in ["book", "appointment", "booking"]):
        return {"reply": "Use the appointment request form on this website. Your request is saved for administrator review; it is not a confirmed appointment until the hospital team contacts you."}
    if any(term in low for term in ["patient", "visitor", "visiting", "parking", "accessibility"]):
        return {"reply": "Please see the Patients & Visitors section for general preparation guidance. Confirm visiting, parking and accessibility arrangements with the hospital team before travelling."}
    if any(term in low for term in ["price", "cost", "insurance", "payment"]):
        return {"reply": "Treatment prices and insurer arrangements have not been verified. Request a written estimate and confirm cover directly before making a decision. Do not share card details in this chat."}
    if any(term in low for term in ["doctor", "nurse", "staff", "team"]):
        return {"reply": "The website lists Dr. Steven, Dr. Ken, Bill, and nursing team members Seraphine, Nancy, Oliver, Ulrich and Susan. Their roles, qualifications, registrations and availability must be verified by the hospital."}
    if any(term in low for term in ["email", "contact", "human", "person"]):
        return {"reply": f"For a general enquiry, email {HOSPITAL_EMAIL}. Please do not send medical records, passwords or payment-card details."}
    if any(term in low for term in ["hello", "hi", "good morning", "good afternoon"]):
        return {"reply": "Hello! I’m Bridget, the automated West Bridge website assistant. I can help with general website information. What would you like to know?"}
    return {"reply": "I’m Bridget, an automated website assistant. I can answer general questions about opening hours, appointment requests, visitors and contact details. I cannot diagnose symptoms or recommend treatment. For medical advice, contact a qualified healthcare professional."}


@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", title="Please try again", message=getattr(error, "description", "Your request could not be processed.")), 400


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", title="Page not found", message="The page you requested could not be found."), 404


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=os.environ.get("FLASK_DEBUG") == "1")
