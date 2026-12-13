import os
import secrets
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

import click
from dotenv import load_dotenv
from flask import Flask, abort, flash, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

load_dotenv()

ROOT = Path(__file__).resolve().parent
INSTANCE = ROOT / "instance"
UPLOADS = INSTANCE / "uploads"
INSTANCE.mkdir(exist_ok=True)
UPLOADS.mkdir(exist_ok=True)
LOCAL_SECRET_PATH = INSTANCE / "local_secret_key"


def get_secret_key():
    configured_key = os.environ.get("SECRET_KEY")
    if configured_key:
        if len(configured_key) < 32:
            raise RuntimeError("SECRET_KEY must be at least 32 characters long.")
        return configured_key
    if os.environ.get("APP_ENV") == "production":
        raise RuntimeError("SECRET_KEY must be configured for production.")
    if not LOCAL_SECRET_PATH.exists():
        LOCAL_SECRET_PATH.write_text(secrets.token_hex(32), encoding="utf-8")
    return LOCAL_SECRET_PATH.read_text(encoding="utf-8").strip()

db = SQLAlchemy()
csrf = CSRFProtect()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(16), nullable=False, index=True)
    status = db.Column(db.String(24), nullable=False, default="active")
    business_name = db.Column(db.String(160))
    services_offered = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    vendor_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(1000), nullable=False, default="")
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    image_filename = db.Column(db.String(255))
    approved = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    vendor = db.relationship("User", backref="services")


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey("service.id"), nullable=False)
    event_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(24), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    customer = db.relationship("User", foreign_keys=[customer_id])
    service = db.relationship("Service", backref="bookings")


class WishlistItem(db.Model):
    customer_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    service_id = db.Column(db.Integer, db.ForeignKey("service.id"), primary_key=True)
    service = db.relationship("Service")


class Enquiry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), nullable=False)
    message = db.Column(db.String(2000), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class Package(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(1000), nullable=False, default="")
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    active = db.Column(db.Boolean, nullable=False, default=True)


def create_app(test_config=None):
    app = Flask(
        __name__,
        template_folder=str(ROOT),
        static_folder=str(ROOT),
        static_url_path="/assets",
    )
    configured_secret = (test_config or {}).get("SECRET_KEY") or get_secret_key()
    app.config.from_mapping(
        SECRET_KEY=configured_secret,
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            "DATABASE_URL", f"sqlite:///{(INSTANCE / 'velsa.sqlite').as_posix()}"
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
        UPLOAD_FOLDER=str(UPLOADS),
    )
    if test_config:
        app.config.update(test_config)
    db.init_app(app)
    csrf.init_app(app)

    @app.cli.command("init-db")
    def init_db():
        """Create database tables."""
        with app.app_context():
            db.create_all()
        click.echo("Database tables are ready.")

    @app.cli.command("create-admin")
    @click.option("--email", prompt=True)
    @click.option("--name", prompt="Admin name", default="Velsa Administrator")
    @click.password_option()
    def create_admin(email, name, password):
        """Create an admin account without a public registration route."""
        normalized_email = email.strip().lower()
        if "@" not in normalized_email or len(normalized_email) > 254:
            raise click.ClickException("Enter a valid email address.")
        if not 12 <= len(password) <= 128:
            raise click.ClickException("Use an admin password between 12 and 128 characters.")
        with app.app_context():
            db.create_all()
            if User.query.filter_by(email=normalized_email).first():
                raise click.ClickException("An account already uses that email address.")
            admin = User(
                name=name.strip(),
                email=normalized_email,
                password_hash=generate_password_hash(password),
                role="admin",
                status="active",
            )
            db.session.add(admin)
            db.session.commit()
        click.echo("Admin account created.")

    @app.context_processor
    def inject_csrf_token():
        from flask_wtf.csrf import generate_csrf

        return {"csrf_token_value": generate_csrf()}

    def current_user():
        user_id = session.get("user_id")
        return db.session.get(User, user_id) if user_id else None

    def role_required(role):
        def decorator(view):
            @wraps(view)
            def wrapped(*args, **kwargs):
                user = current_user()
                if user is None or user.role != role:
                    abort(403)
                if role == "vendor" and user.status != "approved":
                    flash("Your vendor account is awaiting admin approval.", "notice")
                    session.clear()
                    return redirect(url_for("home"))
                if role != "vendor" and user.status != "active":
                    session.clear()
                    abort(403)
                return view(*args, **kwargs)

            return wrapped

        return decorator

    def login_user(user):
        session.clear()
        session["user_id"] = user.id
        session["role"] = user.role

    def auth_error(message, status):
        return jsonify(error=message), status

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/admin/login")
    def admin_login():
        user = current_user()
        if user and user.role == "admin":
            return redirect(url_for("admin_dashboard"))
        return render_template("admin_login.html")

    @app.post("/api/auth/register")
    def register():
        data = request.get_json(silent=True) or request.form
        role = str(data.get("role", "")).strip().lower()
        if role not in {"customer", "vendor"}:
            return auth_error("Choose Customer or Vendor registration.", 400)

        name = str(data.get("name", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        business_name = str(data.get("business", "")).strip()
        services_offered = str(data.get("services", "")).strip()
        if not name or not email or "@" not in email or len(email) > 254 or not 10 <= len(password) <= 128:
            return auth_error("Enter your name and email and use a password with at least 10 characters.", 400)
        if role == "vendor" and (not business_name or not services_offered):
            return auth_error("Enter your business name and services offered.", 400)
        if User.query.filter_by(email=email).first():
            return auth_error("An account with that email already exists.", 409)

        user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
            role=role,
            status="pending" if role == "vendor" else "active",
            business_name=business_name or None,
            services_offered=services_offered or None,
        )
        db.session.add(user)
        db.session.commit()

        if role == "customer":
            login_user(user)
            return jsonify(message="Account created.", redirect=url_for("customer_dashboard")), 201
        return jsonify(message="Registration received. Your account is pending admin approval."), 201

    @app.post("/api/auth/login")
    def login():
        data = request.get_json(silent=True) or request.form
        role = str(data.get("role", "")).strip().lower()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        if role not in {"customer", "vendor", "admin"} or not email or not password:
            return auth_error("Enter valid login details.", 400)

        user = User.query.filter_by(email=email, role=role).first()
        if not user or not check_password_hash(user.password_hash, password):
            return auth_error("Email or password is incorrect.", 401)
        if role == "vendor" and user.status != "approved":
            message = "Your vendor account is pending admin approval." if user.status == "pending" else "This vendor account is not active."
            return auth_error(message, 403)
        if role != "vendor" and user.status != "active":
            return auth_error("This account is disabled.", 403)

        login_user(user)
        dashboard = {
            "customer": "customer_dashboard",
            "vendor": "vendor_dashboard",
            "admin": "admin_dashboard",
        }[role]
        return jsonify(message="Signed in.", redirect=url_for(dashboard))

    @app.post("/admin/login")
    def admin_login_submit():
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email, role="admin").first()
        if (
            not user
            or user.status != "active"
            or not check_password_hash(user.password_hash, password)
        ):
            flash("Admin email or password is incorrect.", "error")
            return redirect(url_for("admin_login"))
        login_user(user)
        return redirect(url_for("admin_dashboard"))

    @app.post("/api/auth/logout")
    def logout():
        session.clear()
        return jsonify(redirect=url_for("home"))

    @app.post("/logout")
    def logout_page():
        session.clear()
        return redirect(url_for("home"))

    @app.get("/customer/dashboard")
    @role_required("customer")
    def customer_dashboard():
        user = current_user()
        bookings = Booking.query.filter_by(customer_id=user.id).order_by(Booking.created_at.desc()).all()
        wishlist = WishlistItem.query.filter_by(customer_id=user.id).all()
        services = Service.query.filter_by(approved=True).order_by(Service.created_at.desc()).all()
        packages = Package.query.filter_by(active=True).all()
        return render_template(
            "dashboard.html", role="customer", user=user, bookings=bookings,
            wishlist=wishlist, services=services, packages=packages,
        )

    @app.get("/vendor/dashboard")
    @role_required("vendor")
    def vendor_dashboard():
        user = current_user()
        services = Service.query.filter_by(vendor_id=user.id).order_by(Service.created_at.desc()).all()
        bookings = (
            Booking.query.join(Service)
            .filter(Service.vendor_id == user.id)
            .order_by(Booking.created_at.desc())
            .all()
        )
        return render_template("dashboard.html", role="vendor", user=user, services=services, bookings=bookings)

    @app.get("/admin/dashboard")
    @role_required("admin")
    def admin_dashboard():
        context = {
            "role": "admin",
            "user": current_user(),
            "customers": User.query.filter_by(role="customer").order_by(User.created_at.desc()).all(),
            "vendors": User.query.filter_by(role="vendor").order_by(User.created_at.desc()).all(),
            "services": Service.query.order_by(Service.created_at.desc()).all(),
            "packages": Package.query.order_by(Package.name).all(),
            "bookings": Booking.query.order_by(Booking.created_at.desc()).all(),
            "enquiries": Enquiry.query.order_by(Enquiry.created_at.desc()).all(),
            "pending_count": User.query.filter_by(role="vendor", status="pending").count(),
        }
        return render_template("dashboard.html", **context)

    @app.post("/customer/profile")
    @role_required("customer")
    def update_profile():
        user = current_user()
        name = request.form.get("name", "").strip()
        if not name:
            abort(400)
        user.name = name
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("customer_dashboard"))

    @app.post("/customer/book")
    @role_required("customer")
    def book_service():
        try:
            service_id = int(request.form.get("service_id", ""))
            event_date = datetime.strptime(request.form.get("event_date", ""), "%Y-%m-%d").date()
        except (TypeError, ValueError):
            abort(400)
        service = db.session.get(Service, service_id)
        if service is None or not service.approved:
            abort(404)
        booking = Booking(customer_id=current_user().id, service_id=service.id, event_date=event_date)
        db.session.add(booking)
        db.session.commit()
        flash("Booking request sent.", "success")
        return redirect(url_for("customer_dashboard"))

    @app.post("/customer/wishlist/<int:service_id>")
    @role_required("customer")
    def toggle_wishlist(service_id):
        service = db.session.get(Service, service_id)
        if service is None or not service.approved:
            abort(404)
        item = db.session.get(WishlistItem, (current_user().id, service.id))
        if item:
            db.session.delete(item)
        else:
            db.session.add(WishlistItem(customer_id=current_user().id, service_id=service.id))
        db.session.commit()
        return redirect(url_for("customer_dashboard"))

    @app.post("/vendor/services")
    @role_required("vendor")
    def create_service():
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        try:
            price = float(request.form.get("price", ""))
        except ValueError:
            abort(400)
        if not name or price < 0:
            abort(400)

        image = request.files.get("image")
        image_filename = None
        if image and image.filename:
            safe_name = secure_filename(image.filename)
            extension = Path(safe_name).suffix.lower()
            if extension not in {".jpg", ".jpeg", ".png", ".webp"}:
                abort(400, description="Upload a JPG, PNG or WebP image.")
            image_filename = f"{secrets.token_hex(16)}{extension}"
            image.save(Path(app.config["UPLOAD_FOLDER"]) / image_filename)

        service = Service(
            vendor_id=current_user().id,
            name=name,
            description=description,
            price=price,
            image_filename=image_filename,
        )
        db.session.add(service)
        db.session.commit()
        flash("Service submitted for admin review.", "success")
        return redirect(url_for("vendor_dashboard"))

    @app.post("/vendor/bookings/<int:booking_id>")
    @role_required("vendor")
    def update_booking(booking_id):
        booking = db.session.get(Booking, booking_id)
        if booking is None or booking.service.vendor_id != current_user().id:
            abort(404)
        status = request.form.get("status", "")
        if status not in {"confirmed", "rejected", "completed"}:
            abort(400)
        booking.status = status
        db.session.commit()
        flash("Booking status updated.", "success")
        return redirect(url_for("vendor_dashboard"))

    @app.post("/admin/vendors/<int:user_id>")
    @role_required("admin")
    def review_vendor(user_id):
        vendor = db.session.get(User, user_id)
        if vendor is None or vendor.role != "vendor":
            abort(404)
        status = request.form.get("status", "")
        if status not in {"approved", "rejected"}:
            abort(400)
        vendor.status = status
        db.session.commit()
        flash(f"Vendor {status}.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/customers/<int:user_id>")
    @role_required("admin")
    def update_customer_status(user_id):
        customer = db.session.get(User, user_id)
        if customer is None or customer.role != "customer":
            abort(404)
        status = request.form.get("status", "")
        if status not in {"active", "disabled"}:
            abort(400)
        customer.status = status
        db.session.commit()
        flash(f"Customer account {status}.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/services/<int:service_id>")
    @role_required("admin")
    def review_service(service_id):
        service = db.session.get(Service, service_id)
        if service is None:
            abort(404)
        service.approved = request.form.get("approved") == "1"
        db.session.commit()
        flash("Service review updated.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/packages")
    @role_required("admin")
    def create_package():
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        try:
            price = float(request.form.get("price", ""))
        except ValueError:
            abort(400)
        if not name or price < 0:
            abort(400)
        db.session.add(Package(name=name, description=description, price=price))
        db.session.commit()
        flash("Package created.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/packages/<int:package_id>/toggle")
    @role_required("admin")
    def toggle_package(package_id):
        package = db.session.get(Package, package_id)
        if package is None:
            abort(404)
        package.active = not package.active
        db.session.commit()
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/bookings/<int:booking_id>")
    @role_required("admin")
    def admin_update_booking(booking_id):
        booking = db.session.get(Booking, booking_id)
        if booking is None:
            abort(404)
        status = request.form.get("status", "")
        if status not in {"pending", "confirmed", "rejected", "completed"}:
            abort(400)
        booking.status = status
        db.session.commit()
        flash("Booking status updated.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.post("/enquiries")
    def create_enquiry():
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        message = request.form.get("message", "").strip()
        if not name or not email or not message:
            abort(400)
        db.session.add(Enquiry(name=name, email=email, message=message))
        db.session.commit()
        flash("Thank you. Your enquiry has been sent.", "success")
        return redirect(url_for("home", _anchor="contact"))

    @app.get("/uploads/<path:filename>")
    def uploaded_image(filename):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
