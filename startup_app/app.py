import os
import random
from functools import wraps

import click
import folium
from flask import (Flask, flash, jsonify, redirect, render_template, request,
                   url_for)
from flask_login import (LoginManager, UserMixin, current_user, login_user,
                         logout_user)
from flask_sqlalchemy import SQLAlchemy
from folium.plugins import HeatMap, MarkerCluster
from markupsafe import escape
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "mysql+pymysql://root:password@localhost/startup_map")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # blocks cross-site form attacks

SECTORS = ["AI/ML", "AgriTech", "CleanTech", "DeepTech", "E-commerce",
           "EdTech", "FinTech", "HealthTech", "Mobility", "SaaS"]
STAGES = ["Bootstrapped", "Seed", "Pre-Series A", "Series A", "Series B", "Series C"]

db = SQLAlchemy(app)
login_manager = LoginManager(app)


# ---------- Models ----------

class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="user")  # user | startup | admin
    created_at = db.Column(db.DateTime, server_default=db.func.now())


class Startup(db.Model):
    __tablename__ = "startups"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    sector = db.Column(db.String(50))
    founded_year = db.Column(db.SmallInteger)
    location = db.Column(db.String(80))
    funding_stage = db.Column(db.String(30))
    funding_amount_cr = db.Column(db.Numeric(8, 2), default=0)
    website = db.Column(db.String(255))
    latitude = db.Column(db.Numeric(9, 6))
    longitude = db.Column(db.Numeric(9, 6))
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    status = db.Column(db.String(10), nullable=False, default="verified")  # verified | pending
    is_hiring = db.Column(db.Boolean, nullable=False, default=False)
    hiring_roles = db.Column(db.String(255))

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "sector": self.sector,
            "founded_year": self.founded_year,
            "location": self.location,
            "funding_stage": self.funding_stage,
            "funding_amount_cr": float(self.funding_amount_cr or 0),
            "website": self.website,
            "latitude": float(self.latitude) if self.latitude is not None else None,
            "longitude": float(self.longitude) if self.longitude is not None else None,
            "claimed": self.owner_id is not None,
            "is_hiring": bool(self.is_hiring),
            "hiring_roles": self.hiring_roles,
        }


class Favorite(db.Model):
    __tablename__ = "favorites"
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    startup_id = db.Column(db.Integer, db.ForeignKey("startups.id", ondelete="CASCADE"), primary_key=True)


class Claim(db.Model):
    __tablename__ = "claims"
    id = db.Column(db.Integer, primary_key=True)
    startup_id = db.Column(db.Integer, db.ForeignKey("startups.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = db.Column(db.String(10), nullable=False, default="pending")  # pending | approved | rejected


# ---------- Auth helpers ----------

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@login_manager.unauthorized_handler
def unauthorized():
    return deny("Login required", 401)


def deny(message, status):
    """JSON for /api/ routes, a message + redirect for website pages."""
    if request.path.startswith("/api/") or request.is_json:
        return jsonify(error=message), status
    flash(message, "error")
    return redirect(url_for("login" if status == 401 else "home"))


def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return deny("Login required", 401)
            if current_user.role not in roles:
                return deny("Forbidden for your account type", 403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def payload():
    """Accept JSON or normal HTML form data."""
    return request.get_json(silent=True) or request.form


# ---------- Website pages ----------

def safe(text):
    """Escape text before it goes into a map popup (also blocks ` and $ tricks)."""
    return str(escape(text if text is not None else "")).replace("`", "&#96;").replace("$", "&#36;")


@app.get("/")
def home():
    total = Startup.query.filter_by(status="verified").count()
    return render_template("home.html", total=total)


@app.get("/map")
def map_page():
    verified = Startup.status == "verified"
    selected = {k: request.args.get(k, "") for k in ("q", "sector", "funding_stage", "location", "hiring")}

    query = Startup.query.filter(verified)
    for field in ("sector", "funding_stage", "location"):
        if selected[field]:
            query = query.filter(getattr(Startup, field) == selected[field])
    if selected["q"]:
        query = query.filter(Startup.name.ilike(f"%{selected['q']}%"))
    if selected["hiring"]:
        query = query.filter(Startup.is_hiring.is_(True))
    startups = query.filter(Startup.latitude.isnot(None)).order_by(Startup.name).all()

    # Build the Folium map: clustered markers + a heatmap layer you can switch on
    m = folium.Map(location=[12.95, 77.65], zoom_start=11, tiles="OpenStreetMap")
    cluster = MarkerCluster(name="Startups").add_to(m)
    for s in startups:
        site = ""
        if (s.website or "").startswith(("http://", "https://")):
            site = f'<br><a href="{safe(s.website)}" target="_blank" rel="noopener">Website</a>'
        hire = f"<br><b>Hiring:</b> {safe(s.hiring_roles or 'open roles')}" if s.is_hiring else ""
        popup = (f"<b>{safe(s.name)}</b><br>Sector: {safe(s.sector)}<br>"
                 f"Founded: {s.founded_year}<br>Area: {safe(s.location)}<br>"
                 f"Stage: {safe(s.funding_stage)}<br>Funding: &#8377;{float(s.funding_amount_cr or 0)} Cr{hire}{site}")
        folium.Marker([float(s.latitude), float(s.longitude)],
                      popup=folium.Popup(popup, max_width=260), tooltip=safe(s.name)).add_to(cluster)
    HeatMap([[float(s.latitude), float(s.longitude)] for s in startups],
            name="Heatmap", show=False, radius=18).add_to(m)
    folium.LayerControl().add_to(m)

    def options(column):
        rows = db.session.query(column).filter(verified).distinct().order_by(column).all()
        return [r[0] for r in rows if r[0]]

    favorite_ids = set()
    if current_user.is_authenticated and current_user.role == "user":
        favorite_ids = {f.startup_id for f in Favorite.query.filter_by(user_id=current_user.id)}

    return render_template("map.html", map_html=m._repr_html_(), startups=startups, selected=selected,
                           favorite_ids=favorite_ids,
                           sectors=options(Startup.sector), stages=options(Startup.funding_stage),
                           locations=options(Startup.location))


# ---------- Auth routes (website pages + JSON API) ----------

def fail(message, status, template):
    if request.is_json:
        return jsonify(error=message), status
    flash(message, "error")
    return render_template(template), status


def after_login_page(user):
    if user.role == "admin":
        return redirect(url_for("admin_page"))
    return redirect(url_for("dashboard" if user.role == "startup" else "map_page"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")
    data = payload()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role = data.get("role", "user")
    if role not in ("user", "startup"):  # admins are created from the command line only
        return fail("role must be 'user' or 'startup'", 400, "register.html")
    if "@" not in email or len(password) < 8:
        return fail("Valid email and a password of 8+ characters required", 400, "register.html")
    if User.query.filter_by(email=email).first():
        return fail("Email already registered", 409, "register.html")
    user = User(email=email, password_hash=generate_password_hash(password), role=role)
    db.session.add(user)
    db.session.commit()
    login_user(user)
    if request.is_json:
        return jsonify(id=user.id, email=user.email, role=user.role), 201
    flash("Welcome! Your account was created.", "ok")
    return after_login_page(user)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")
    data = payload()
    user = User.query.filter_by(email=(data.get("email") or "").strip().lower()).first()
    if not user or not check_password_hash(user.password_hash, data.get("password") or ""):
        return fail("Invalid email or password", 401, "login.html")
    login_user(user)
    if request.is_json:
        return jsonify(id=user.id, email=user.email, role=user.role)
    flash("Logged in.", "ok")
    return after_login_page(user)


@app.post("/logout")
def logout():
    logout_user()
    if not request.form.get("web"):
        return jsonify(ok=True)
    flash("You have been logged out.", "ok")
    return redirect(url_for("home"))


@app.get("/me")
def me():
    if not current_user.is_authenticated:
        return jsonify(authenticated=False)
    return jsonify(authenticated=True, id=current_user.id,
                   email=current_user.email, role=current_user.role)


# ---------- Public map data ----------

@app.get("/api/startups")
def list_startups():
    q = Startup.query.filter_by(status="verified")
    for field in ("sector", "location", "funding_stage"):
        value = request.args.get(field)
        if value:
            q = q.filter(getattr(Startup, field) == value)
    search = request.args.get("q")
    if search:
        q = q.filter(Startup.name.ilike(f"%{search}%"))
    return jsonify([s.to_dict() for s in q.all()])


@app.get("/api/startups/<int:startup_id>")
def get_startup(startup_id):
    s = Startup.query.filter_by(id=startup_id, status="verified").first_or_404()
    return jsonify(s.to_dict())


@app.get("/api/stats")
def stats():
    verified = Startup.status == "verified"

    def count_by(column):
        n = db.func.count(Startup.id)
        rows = (db.session.query(column, n).filter(verified)
                .group_by(column).order_by(n.desc()).all())
        return [{"label": label, "count": count} for label, count in rows]

    total = Startup.query.filter(verified).count()
    funding = db.session.query(db.func.sum(Startup.funding_amount_cr)).filter(verified).scalar()
    return jsonify(total=total, total_funding_cr=float(funding or 0),
                   by_sector=count_by(Startup.sector),
                   by_location=count_by(Startup.location),
                   by_stage=count_by(Startup.funding_stage))


@app.get("/api/heatmap")
def heatmap():
    rows = (db.session.query(Startup.latitude, Startup.longitude)
            .filter(Startup.status == "verified", Startup.latitude.isnot(None)).all())
    return jsonify([[float(lat), float(lng)] for lat, lng in rows])


# ---------- User role: favorites ----------

@app.get("/api/favorites")
@role_required("user")
def my_favorites():
    items = (Startup.query.join(Favorite, Favorite.startup_id == Startup.id)
             .filter(Favorite.user_id == current_user.id).all())
    return jsonify([s.to_dict() for s in items])


@app.post("/api/favorites/<int:startup_id>")
@role_required("user")
def add_favorite(startup_id):
    Startup.query.filter_by(id=startup_id, status="verified").first_or_404()
    if not db.session.get(Favorite, (current_user.id, startup_id)):
        db.session.add(Favorite(user_id=current_user.id, startup_id=startup_id))
        db.session.commit()
    return jsonify(ok=True), 201


@app.delete("/api/favorites/<int:startup_id>")
@role_required("user")
def remove_favorite(startup_id):
    fav = db.session.get(Favorite, (current_user.id, startup_id))
    if fav:
        db.session.delete(fav)
        db.session.commit()
    return jsonify(ok=True)


# ---------- Startup role: manage own listing ----------

EDITABLE = ["name", "sector", "founded_year", "location", "funding_stage",
            "funding_amount_cr", "website", "latitude", "longitude"]


@app.post("/api/startups")
@role_required("startup")
def create_startup():
    data = payload()
    if not data.get("name"):
        return jsonify(error="name is required"), 400
    fields = {k: data[k] for k in EDITABLE if data.get(k) not in (None, "")}
    s = Startup(owner_id=current_user.id, status="pending", **fields)  # admin must approve
    db.session.add(s)
    db.session.commit()
    return jsonify(s.to_dict()), 201


@app.put("/api/startups/<int:startup_id>")
@role_required("startup", "admin")
def update_startup(startup_id):
    s = db.get_or_404(Startup, startup_id)
    if current_user.role != "admin" and s.owner_id != current_user.id:
        return jsonify(error="You can only edit your own startup"), 403
    data = payload()
    for field in EDITABLE:
        if field in data:
            setattr(s, field, data[field])
    db.session.commit()
    return jsonify(s.to_dict())


@app.post("/api/startups/<int:startup_id>/claim")
@role_required("startup")
def claim_startup(startup_id):
    s = db.get_or_404(Startup, startup_id)
    if s.owner_id:
        return jsonify(error="This startup already has an owner"), 409
    if Claim.query.filter_by(startup_id=startup_id, user_id=current_user.id, status="pending").first():
        return jsonify(error="You already have a pending claim"), 409
    db.session.add(Claim(startup_id=startup_id, user_id=current_user.id))
    db.session.commit()
    return jsonify(message="Claim submitted, waiting for admin approval"), 201


# ---------- Admin role ----------

@app.get("/api/admin/pending")
@role_required("admin")
def admin_pending():
    startups = Startup.query.filter_by(status="pending").all()
    claims = Claim.query.filter_by(status="pending").all()
    return jsonify(
        startups=[s.to_dict() for s in startups],
        claims=[{"id": c.id, "startup_id": c.startup_id, "user_id": c.user_id} for c in claims])


@app.post("/api/admin/startups/<int:startup_id>/approve")
@role_required("admin")
def approve_startup(startup_id):
    s = db.get_or_404(Startup, startup_id)
    s.status = "verified"
    db.session.commit()
    return jsonify(s.to_dict())


@app.post("/api/admin/claims/<int:claim_id>/<action>")
@role_required("admin")
def decide_claim(claim_id, action):
    if action not in ("approve", "reject"):
        return jsonify(error="action must be approve or reject"), 400
    claim = db.get_or_404(Claim, claim_id)
    if action == "approve":
        claim.status = "approved"
        db.session.get(Startup, claim.startup_id).owner_id = claim.user_id
    else:
        claim.status = "rejected"
    db.session.commit()
    return jsonify(ok=True, status=claim.status)


# ---------- Website pages for each role ----------

@app.get("/favorites")
@role_required("user")
def favorites_page():
    items = (Startup.query.join(Favorite, Favorite.startup_id == Startup.id)
             .filter(Favorite.user_id == current_user.id, Startup.status == "verified")
             .order_by(Startup.name).all())
    return render_template("favorites.html", startups=items)


@app.post("/favorites/<int:startup_id>/toggle")
@role_required("user")
def toggle_favorite(startup_id):
    s = Startup.query.filter_by(id=startup_id, status="verified").first_or_404()
    fav = db.session.get(Favorite, (current_user.id, startup_id))
    if fav:
        db.session.delete(fav)
        flash(f"Removed {s.name} from your favorites.", "ok")
    else:
        db.session.add(Favorite(user_id=current_user.id, startup_id=startup_id))
        flash(f"Saved {s.name} to your favorites.", "ok")
    db.session.commit()
    back = request.referrer
    if back and back.startswith(request.host_url):
        return redirect(back)
    return redirect(url_for("favorites_page"))


@app.get("/dashboard")
@role_required("startup")
def dashboard():
    mine = Startup.query.filter_by(owner_id=current_user.id).order_by(Startup.id.desc()).all()
    areas = [r[0] for r in db.session.query(Startup.location)
             .filter(Startup.status == "verified").distinct().order_by(Startup.location) if r[0]]
    return render_template("dashboard.html", startups=mine, sectors=SECTORS, stages=STAGES, areas=areas)


@app.post("/dashboard/add")
@role_required("startup")
def dashboard_add():
    f = request.form
    name = (f.get("name") or "").strip()
    area = (f.get("location") or "").strip()
    try:
        year = int(f["founded_year"]) if f.get("founded_year") else None
        funding = float(f.get("funding_amount_cr") or 0)
    except ValueError:
        flash("Founded year and funding must be numbers.", "error")
        return redirect(url_for("dashboard"))

    # No coordinates needed: the pin goes to the middle of the chosen area
    # (the average position of the startups already there).
    centre = (db.session.query(db.func.avg(Startup.latitude), db.func.avg(Startup.longitude))
              .filter(Startup.status == "verified", Startup.location == area).first())
    if not name:
        flash("Please enter the startup name.", "error")
    elif not centre or centre[0] is None:
        flash("Please choose an area from the list.", "error")
    else:
        # small random nudge so pins in the same area don't sit exactly on top of each other
        lat = round(float(centre[0]) + random.uniform(-0.004, 0.004), 6)
        lng = round(float(centre[1]) + random.uniform(-0.004, 0.004), 6)
        db.session.add(Startup(
            owner_id=current_user.id, status="pending", name=name,
            sector=f.get("sector"), founded_year=year, location=area,
            funding_stage=f.get("funding_stage"), funding_amount_cr=funding,
            website=(f.get("website") or "").strip(), latitude=lat, longitude=lng))
        db.session.commit()
        flash("Submitted! It will appear on the map after admin approval.", "ok")
    return redirect(url_for("dashboard"))


@app.get("/admin")
@role_required("admin")
def admin_page():
    q = (request.args.get("q") or "").strip()
    pending = Startup.query.filter_by(status="pending").order_by(Startup.id).all()
    live_query = Startup.query.filter_by(status="verified")
    if q:
        live_query = live_query.filter(Startup.name.ilike(f"%{q}%"))
    live_total = live_query.count()
    live = live_query.order_by(Startup.name).limit(50).all()
    return render_template("admin.html", pending=pending, live=live, live_total=live_total, q=q)


@app.post("/admin/approve/<int:startup_id>")
@role_required("admin")
def admin_approve(startup_id):
    s = db.get_or_404(Startup, startup_id)
    s.status = "verified"
    db.session.commit()
    flash(f"Approved {s.name}. It is now on the map.", "ok")
    return redirect(url_for("admin_page"))


def delete_startup(s):
    """Delete a startup together with its favorites and claims."""
    Favorite.query.filter_by(startup_id=s.id).delete()
    Claim.query.filter_by(startup_id=s.id).delete()
    db.session.delete(s)
    db.session.commit()


@app.post("/admin/reject/<int:startup_id>")
@role_required("admin")
def admin_reject(startup_id):
    s = db.get_or_404(Startup, startup_id)
    if s.status != "pending":
        flash("Only startups waiting for approval can be rejected.", "error")
    else:
        delete_startup(s)
        flash(f"Rejected {s.name}. The request was deleted.", "ok")
    return redirect(url_for("admin_page"))


@app.post("/admin/remove/<int:startup_id>")
@role_required("admin")
def admin_remove(startup_id):
    s = db.get_or_404(Startup, startup_id)
    if s.status != "verified":
        flash("Use Reject for startups that are waiting for approval.", "error")
    else:
        delete_startup(s)
        flash(f"Removed {s.name} from the map.", "ok")
    return redirect(url_for("admin_page", q=request.form.get("q", "")))


# ---------- Hiring ----------

@app.get("/hiring")
def hiring_page():
    sector = request.args.get("sector", "")
    hiring = (Startup.status == "verified") & (Startup.is_hiring.is_(True))
    query = Startup.query.filter(hiring)
    if sector:
        query = query.filter(Startup.sector == sector)
    startups = query.order_by(Startup.name).all()
    sectors = [r[0] for r in db.session.query(Startup.sector).filter(hiring).distinct()
               .order_by(Startup.sector) if r[0]]
    return render_template("hiring.html", startups=startups, sector=sector, sectors=sectors)


@app.post("/dashboard/hiring/<int:startup_id>")
@role_required("startup")
def dashboard_hiring(startup_id):
    s = Startup.query.filter_by(id=startup_id, owner_id=current_user.id).first_or_404()
    s.is_hiring = bool(request.form.get("is_hiring"))
    roles = (request.form.get("hiring_roles") or "").strip()[:255]
    s.hiring_roles = roles or None
    db.session.commit()
    if s.is_hiring:
        flash(f"{s.name} is now shown as hiring.", "ok")
    else:
        flash(f"{s.name} is no longer shown as hiring.", "ok")
    return redirect(url_for("dashboard"))


# ---------- Command-line helpers ----------

@app.cli.command("init-db")
def init_db():
    """Create all tables (alternative to running schema.sql)."""
    db.create_all()
    print("Tables created.")


@app.cli.command("create-admin")
@click.argument("email")
@click.argument("password")
def create_admin(email, password):
    db.session.add(User(email=email.lower(), password_hash=generate_password_hash(password), role="admin"))
    db.session.commit()
    print(f"Admin {email} created.")


if __name__ == "__main__":
    app.run(debug=True)