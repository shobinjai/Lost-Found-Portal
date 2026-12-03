import base64
import binascii
import os
import uuid
from datetime import datetime
from functools import wraps

import click
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from config import Config
import db
from matching import find_matches, explain_match

CATEGORIES = [
    "Electronics", "Bags & Wallets", "ID & Documents",
    "Keys", "Jewelry", "Apparels", "Books", "Other",
]

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
MAX_IMAGE_BYTES = 6 * 1024 * 1024  # 6 MB


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
    os.makedirs(os.path.join(app.static_folder, "uploads", "items"), exist_ok=True)
    db.init_app(app)
    register_cli(app)
    register_routes(app)
    return app


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        uid = session.get("user_id")
        if not uid:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        if session.get("user_type") == "user":
            u = db.query("SELECT user_id, COALESCE(status, 'Active') AS status FROM users WHERE user_id=%s", (uid,), fetchone=True)
            if not u:
                session.clear()
                flash("Your account is no longer active.", "error")
                return redirect(url_for("login"))
            if u["status"] == "Suspended":
                session.clear()
                flash("Your account has been suspended by an administrator.", "error")
                return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("user_type") != "admin":
            flash("Admin access required.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def current_user_id():
    return session.get("user_id")


def _ensure_image_columns(app):
    """Add image_path and user status columns if upgrading an older DB."""
    if app.extensions.get("image_cols_checked"):
        return
    try:
        if db.is_sqlite():
            for table in ("lost_items", "found_items"):
                cols = db.query(f"PRAGMA table_info({table})")
                if not any(c.get("name") == "image_path" for c in cols):
                    db.execute(f"ALTER TABLE {table} ADD COLUMN image_path TEXT DEFAULT NULL")
            u_cols = db.query("PRAGMA table_info(users)")
            if not any(c.get("name") == "status" for c in u_cols):
                db.execute("ALTER TABLE users ADD COLUMN status TEXT DEFAULT 'Active'")
        else:
            for table in ("lost_items", "found_items"):
                col = db.query(
                    "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME='image_path'",
                    (app.config["MYSQL_DB"], table),
                    fetchone=True,
                )
                if not col:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN image_path VARCHAR(255) DEFAULT NULL")
            u_col = db.query(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA=%s AND TABLE_NAME='users' AND COLUMN_NAME='status'",
                (app.config["MYSQL_DB"],),
                fetchone=True,
            )
            if not u_col:
                db.execute("ALTER TABLE users ADD COLUMN status VARCHAR(20) DEFAULT 'Active'")
        app.extensions["image_cols_checked"] = True
        app.extensions["has_image_cols"] = True
    except Exception:
        app.extensions["image_cols_checked"] = True
        app.extensions["has_image_cols"] = False


def _save_item_image(app, file_storage, data_url):
    """Validate and save an uploaded file or live-camera data URL. Returns (rel_path, error)."""
    upload_dir = os.path.join(app.static_folder, "uploads", "items")
    os.makedirs(upload_dir, exist_ok=True)

    if file_storage and file_storage.filename:
        filename = secure_filename(file_storage.filename)
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            return None, "Please upload a valid image (PNG, JPG, WEBP, or GIF)."
        raw = file_storage.read()
        if len(raw) > MAX_IMAGE_BYTES:
            return None, "Image is too large (max 6 MB)."
        if not raw:
            return None, None
        out_name = f"{uuid.uuid4().hex}.{ext}"
        with open(os.path.join(upload_dir, out_name), "wb") as fh:
            fh.write(raw)
        return f"uploads/items/{out_name}", None

    if data_url and data_url.startswith("data:image/"):
        try:
            header, b64 = data_url.split(",", 1)
            mime_part = header.split(";")[0].split("/")[-1].lower()
            ext = "jpg" if mime_part == "jpeg" else mime_part
            if ext not in ALLOWED_IMAGE_EXTENSIONS:
                return None, "Unsupported camera image format."
            raw = base64.b64decode(b64, validate=True)
        except (ValueError, binascii.Error):
            return None, "Invalid captured image data."
        if len(raw) > MAX_IMAGE_BYTES:
            return None, "Captured image exceeds 6 MB limit."
        out_name = f"{uuid.uuid4().hex}.{ext}"
        with open(os.path.join(upload_dir, out_name), "wb") as fh:
            fh.write(raw)
        return f"uploads/items/{out_name}", None

    return None, None


def _portal_stats():
    """Return aggregate portal counters safely."""
    lost = db.query("SELECT COUNT(*) c FROM lost_items", fetchone=True)["c"]
    found = db.query("SELECT COUNT(*) c FROM found_items", fetchone=True)["c"]
    matched = db.query(
        "SELECT (SELECT COUNT(*) FROM lost_items WHERE status='Matched') + "
        "(SELECT COUNT(*) FROM found_items WHERE status='Matched') c", fetchone=True
    )["c"] // 2
    returned = db.query(
        "SELECT (SELECT COUNT(*) FROM lost_items WHERE status='Returned') + "
        "(SELECT COUNT(*) FROM found_items WHERE status='Returned') c", fetchone=True
    )["c"] // 2
    total_cases = lost + found
    recovery_rate = round((returned * 2 / total_cases) * 100) if total_cases else 0
    return {
        "lost": lost,
        "found": found,
        "matched": matched,
        "returned": returned,
        "recovery_rate": min(recovery_rate, 100),
    }


def _safe_portal_stats():
    try:
        return _portal_stats()
    except Exception:
        return {"lost": 0, "found": 0, "matched": 0, "returned": 0, "recovery_rate": 0}


def _user_match_notifications(uid):
    """Build match notifications for a user: keyword-matched found items & confirmed match chats."""
    items = []
    if not uid:
        return items
    try:
        open_lost = db.query("SELECT * FROM lost_items WHERE user_id=%s AND status='Lost' ORDER BY created_at DESC", (uid,))
        all_found = db.query("SELECT * FROM found_items WHERE status='Found'")
        for lost_item in open_lost:
            candidates = find_matches(lost_item, all_found)
            if candidates:
                top_cand = candidates[0]
                info = explain_match(lost_item, top_cand)
                img = top_cand.get("image_path")
                items.append({
                    "id": f"match-{lost_item['lost_id']}-{top_cand['found_id']}",
                    "kind": "match_found",
                    "title": f"{len(candidates)} match{'es' if len(candidates) > 1 else ''} found for {lost_item['item_name']}",
                    "subtitle": f"#LT{lost_item['lost_id']} · {info['confidence']}",
                    "url": url_for("matches"),
                    "badge": info["confidence"],
                    "image_url": url_for("static", filename=img) if img else None,
                })

        matched_found = db.query(
            "SELECT * FROM found_items WHERE user_id=%s AND status='Matched' AND matched_lost_id IS NOT NULL ORDER BY created_at DESC",
            (uid,),
        )
        for f in matched_found:
            img = f.get("image_path")
            items.append({
                "id": f"chat-f-{f['found_id']}",
                "kind": "chat_active",
                "title": f"Owner matched your found {f['item_name']}",
                "subtitle": f"#FT{f['found_id']} · Chat is now active",
                "url": url_for("chat_view", lost_id=f["matched_lost_id"], found_id=f["found_id"]),
                "badge": "Chat Active",
                "image_url": url_for("static", filename=img) if img else None,
            })

        matched_lost = db.query(
            "SELECT * FROM lost_items WHERE user_id=%s AND status='Matched' AND matched_found_id IS NOT NULL ORDER BY created_at DESC",
            (uid,),
        )
        for l in matched_lost:
            img = l.get("image_path")
            items.append({
                "id": f"chat-l-{l['lost_id']}",
                "kind": "chat_active",
                "title": f"Chat active for {l['item_name']}",
                "subtitle": f"#LT{l['lost_id']} · Coordinate handover",
                "url": url_for("chat_view", lost_id=l["lost_id"], found_id=l["matched_found_id"]),
                "badge": "Matched",
                "image_url": url_for("static", filename=img) if img else None,
            })
    except Exception:
        return []
    return items


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
def register_routes(app):

    @app.before_request
    def ensure_schema():
        if request.endpoint and request.endpoint != "static":
            _ensure_image_columns(app)

    @app.errorhandler(413)
    def handle_file_too_large(_err):
        flash("Uploaded photo exceeds the 8 MB limit. Please use a smaller image.", "error")
        return redirect(request.referrer or url_for("dashboard"))

    @app.context_processor
    def inject_globals():
        notifs = []
        if session.get("user_id") and session.get("user_type") == "user":
            notifs = _user_match_notifications(session["user_id"])
        return {
            "categories": CATEGORIES,
            "session": session,
            "notifications": notifs,
            "notif_count": len(notifs),
        }

    # ---------------- Home / Auth ----------------
    @app.route("/")
    def index():
        if session.get("user_type") == "admin":
            return redirect(url_for("admin_dashboard"))
        if session.get("user_id"):
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        portal_stats = _safe_portal_stats()
        if request.method == "POST":
            name = request.form["name"].strip()
            email = request.form["email"].strip().lower()
            phone = request.form.get("phone", "").strip()
            address = request.form.get("address", "").strip()
            password = request.form["password"]
            confirm = request.form["confirm_password"]

            if not name or not email or not password:
                flash("Name, email and password are required.", "error")
                return render_template("register.html", portal_stats=portal_stats)
            if password != confirm:
                flash("Passwords do not match.", "error")
                return render_template("register.html", portal_stats=portal_stats)

            existing = db.query("SELECT user_id FROM users WHERE email=%s", (email,), fetchone=True)
            if existing:
                flash("An account with that email already exists.", "error")
                return render_template("register.html", portal_stats=portal_stats)

            hashed = generate_password_hash(password)
            db.execute(
                "INSERT INTO users (name, email, password, phone, address) VALUES (%s,%s,%s,%s,%s)",
                (name, email, hashed, phone, address),
            )
            flash("Account created successfully. Please log in.", "success")
            return redirect(url_for("login"))

        return render_template("register.html", portal_stats=portal_stats)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        portal_stats = _safe_portal_stats()
        if request.method == "POST":
            email = request.form["email"].strip().lower()
            password = request.form["password"]

            admin = db.query("SELECT * FROM admin WHERE email=%s", (email,), fetchone=True)
            if admin and check_password_hash(admin["password"], password):
                session.clear()
                session["user_id"] = admin["admin_id"]
                session["user_type"] = "admin"
                session["name"] = admin["name"]
                flash(f"Welcome back, {admin['name']}.", "success")
                return redirect(url_for("admin_dashboard"))

            user = db.query("SELECT * FROM users WHERE email=%s", (email,), fetchone=True)
            if user and check_password_hash(user["password"], password):
                if user.get("status") == "Suspended":
                    flash("Your account has been suspended. Please contact the administrator.", "error")
                    return render_template("login.html", portal_stats=portal_stats)
                session.clear()
                session["user_id"] = user["user_id"]
                session["user_type"] = "user"
                session["name"] = user["name"]
                flash(f"Welcome back, {user['name']}.", "success")
                return redirect(url_for("dashboard"))

            flash("Incorrect email or password.", "error")

        return render_template("login.html", portal_stats=portal_stats)

    @app.route("/logout")
    def logout():
        session.clear()
        flash("You have been logged out.", "success")
        return redirect(url_for("login"))

    # ---------------- Dashboard ----------------
    @app.route("/dashboard")
    @login_required
    def dashboard():
        uid = current_user_id()
        stats = _portal_stats()
        my_lost = db.query("SELECT * FROM lost_items WHERE user_id=%s ORDER BY created_at DESC LIMIT 4", (uid,))
        my_found = db.query("SELECT * FROM found_items WHERE user_id=%s ORDER BY created_at DESC LIMIT 4", (uid,))

        open_lost = db.query("SELECT * FROM lost_items WHERE user_id=%s AND status='Lost'", (uid,))
        all_found = db.query("SELECT * FROM found_items WHERE status='Found'")
        pending_matches = sum(1 for item in open_lost if find_matches(item, all_found))

        recent_lost_alerts = db.query(
            "SELECT * FROM lost_items WHERE status='Lost' ORDER BY created_at DESC LIMIT 6"
        )
        recent_returned = db.query(
            "SELECT * FROM lost_items WHERE status='Returned' ORDER BY created_at DESC LIMIT 4"
        )
        cat_rows = db.query(
            "SELECT category, COUNT(*) c FROM lost_items WHERE status='Lost' GROUP BY category"
        )
        category_counts = {r["category"]: r["c"] for r in cat_rows}
        return render_template(
            "dashboard.html",
            stats=stats,
            my_lost=my_lost,
            my_found=my_found,
            pending_matches=pending_matches,
            recent_lost_alerts=recent_lost_alerts,
            recent_returned=recent_returned,
            category_counts=category_counts,
        )

    @app.route("/api/live-feed")
    @login_required
    def api_live_feed():
        uid = current_user_id()
        stats = _portal_stats()
        open_lost = db.query("SELECT * FROM lost_items WHERE user_id=%s AND status='Lost'", (uid,))
        all_found = db.query("SELECT * FROM found_items WHERE status='Found'")
        pending_matches = sum(1 for item in open_lost if find_matches(item, all_found))

        alerts = db.query(
            "SELECT * FROM lost_items WHERE status IN ('Lost','Returned') ORDER BY created_at DESC LIMIT 6"
        )
        feed_items = []
        for a in alerts:
            img = a.get("image_path")
            feed_items.append({
                "id": a["lost_id"],
                "ticket_code": f"#LT{a['lost_id']}",
                "item_name": a["item_name"],
                "category": a["category"],
                "location": a["location"],
                "status": a["status"],
                "date": a["lost_date"].strftime("%d %b %Y") if a.get("lost_date") else "",
                "image_url": url_for("static", filename=img) if img else None,
            })
        return jsonify({
            "stats": stats,
            "pending_matches": pending_matches,
            "feed": feed_items,
            "updated_at": datetime.now().strftime("%I:%M:%S %p"),
        })

    @app.route("/api/notifications")
    @login_required
    def api_notifications():
        if session.get("user_type") != "user":
            return jsonify({"count": 0, "items": []})
        items = _user_match_notifications(current_user_id())
        return jsonify({"count": len(items), "items": items})

    # ---------------- User Profile ----------------
    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile():
        if session.get("user_type") == "admin":
            return redirect(url_for("admin_dashboard"))
        uid = current_user_id()
        user = db.query("SELECT * FROM users WHERE user_id=%s", (uid,), fetchone=True)
        if not user:
            session.clear()
            return redirect(url_for("login"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            phone = request.form.get("phone", "").strip()
            address = request.form.get("address", "").strip()
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")

            if not name:
                flash("Full name cannot be empty.", "error")
                return redirect(url_for("profile"))
            if new_pw and new_pw != confirm_pw:
                flash("New passwords do not match.", "error")
                return redirect(url_for("profile"))

            if new_pw:
                db.execute(
                    "UPDATE users SET name=%s, phone=%s, address=%s, password=%s WHERE user_id=%s",
                    (name, phone, address, generate_password_hash(new_pw), uid),
                )
            else:
                db.execute(
                    "UPDATE users SET name=%s, phone=%s, address=%s WHERE user_id=%s",
                    (name, phone, address, uid),
                )
            session["name"] = name
            flash("Profile updated successfully.", "success")
            return redirect(url_for("profile"))

        user_stats = {
            "lost": db.query("SELECT COUNT(*) c FROM lost_items WHERE user_id=%s", (uid,), fetchone=True)["c"],
            "found": db.query("SELECT COUNT(*) c FROM found_items WHERE user_id=%s", (uid,), fetchone=True)["c"],
            "matched": (
                db.query("SELECT COUNT(*) c FROM lost_items WHERE user_id=%s AND status='Matched'", (uid,), fetchone=True)["c"]
                + db.query("SELECT COUNT(*) c FROM found_items WHERE user_id=%s AND status='Matched'", (uid,), fetchone=True)["c"]
            ),
            "returned": (
                db.query("SELECT COUNT(*) c FROM lost_items WHERE user_id=%s AND status='Returned'", (uid,), fetchone=True)["c"]
                + db.query("SELECT COUNT(*) c FROM found_items WHERE user_id=%s AND status='Returned'", (uid,), fetchone=True)["c"]
            ),
        }
        return render_template("profile.html", user=user, user_stats=user_stats)

    # ---------------- Report lost / found ----------------
    @app.route("/report/lost", methods=["GET", "POST"])
    @login_required
    def report_lost():
        if request.method == "POST":
            image_path, img_err = _save_item_image(
                app,
                request.files.get("item_image"),
                request.form.get("captured_image_data"),
            )
            if img_err:
                flash(img_err, "error")
                return render_template("report_form.html", kind="lost", today=datetime.now().strftime("%Y-%m-%d"))

            base_data = (
                current_user_id(),
                request.form["item_name"].strip(),
                request.form["category"],
                request.form["description"].strip(),
                request.form["location"].strip(),
                request.form["date"],
            )
            if app.extensions.get("has_image_cols", True):
                try:
                    new_id = db.execute(
                        "INSERT INTO lost_items (user_id,item_name,category,description,location,lost_date,image_path) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        base_data + (image_path,),
                    )
                except Exception:
                    new_id = db.execute(
                        "INSERT INTO lost_items (user_id,item_name,category,description,location,lost_date) "
                        "VALUES (%s,%s,%s,%s,%s,%s)",
                        base_data,
                    )
            else:
                new_id = db.execute(
                    "INSERT INTO lost_items (user_id,item_name,category,description,location,lost_date) "
                    "VALUES (%s,%s,%s,%s,%s,%s)",
                    base_data,
                )
            new_lost = db.query("SELECT * FROM lost_items WHERE lost_id=%s", (new_id,), fetchone=True)
            all_found = db.query("SELECT * FROM found_items WHERE status='Found'")
            hits = find_matches(new_lost, all_found) if new_lost else []
            if hits:
                flash(
                    f"Lost item ticket #LT{new_id} created — {len(hits)} keyword match{'es' if len(hits) > 1 else ''} found! Check Matches.",
                    "success",
                )
            else:
                flash(f"Lost item ticket #LT{new_id} created.", "success")
            return redirect(url_for("my_items"))
        return render_template("report_form.html", kind="lost", today=datetime.now().strftime("%Y-%m-%d"))

    @app.route("/report/found", methods=["GET", "POST"])
    @login_required
    def report_found():
        if request.method == "POST":
            image_path, img_err = _save_item_image(
                app,
                request.files.get("item_image"),
                request.form.get("captured_image_data"),
            )
            if img_err:
                flash(img_err, "error")
                return render_template("report_form.html", kind="found", today=datetime.now().strftime("%Y-%m-%d"))

            base_data = (
                current_user_id(),
                request.form["item_name"].strip(),
                request.form["category"],
                request.form["description"].strip(),
                request.form["location"].strip(),
                request.form["date"],
            )
            if app.extensions.get("has_image_cols", True):
                try:
                    new_id = db.execute(
                        "INSERT INTO found_items (user_id,item_name,category,description,location,found_date,image_path) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        base_data + (image_path,),
                    )
                except Exception:
                    new_id = db.execute(
                        "INSERT INTO found_items (user_id,item_name,category,description,location,found_date) "
                        "VALUES (%s,%s,%s,%s,%s,%s)",
                        base_data,
                    )
            else:
                new_id = db.execute(
                    "INSERT INTO found_items (user_id,item_name,category,description,location,found_date) "
                    "VALUES (%s,%s,%s,%s,%s,%s)",
                    base_data,
                )
            new_found = db.query("SELECT * FROM found_items WHERE found_id=%s", (new_id,), fetchone=True)
            open_lost = db.query("SELECT * FROM lost_items WHERE status='Lost'")
            matched_owners = sum(1 for l in open_lost if new_found and find_matches(l, [new_found]))
            if matched_owners:
                flash(
                    f"Found item ticket #FT{new_id} created — {matched_owners} matching lost-ticket holder{'s' if matched_owners > 1 else ''} notified!",
                    "success",
                )
            else:
                flash(f"Found item ticket #FT{new_id} created.", "success")
            return redirect(url_for("my_items"))
        return render_template("report_form.html", kind="found", today=datetime.now().strftime("%Y-%m-%d"))

    # ---------------- My items ----------------
    @app.route("/my-items")
    @login_required
    def my_items():
        uid = current_user_id()
        lost = db.query("SELECT * FROM lost_items WHERE user_id=%s ORDER BY created_at DESC", (uid,))
        found = db.query("SELECT * FROM found_items WHERE user_id=%s ORDER BY created_at DESC", (uid,))
        return render_template("my_items.html", lost=lost, found=found)

    # ---------------- Matches ----------------
    @app.route("/matches")
    @login_required
    def matches():
        uid = current_user_id()
        my_lost = db.query("SELECT * FROM lost_items WHERE user_id=%s AND status='Lost'", (uid,))
        all_found = db.query("SELECT * FROM found_items WHERE status='Found'")
        results = []
        for lost_item in my_lost:
            candidates = find_matches(lost_item, all_found)
            enriched = [{**c, "match_info": explain_match(lost_item, c)} for c in candidates]
            results.append((lost_item, enriched))
        # Access to this page at all requires at least one lost ticket ever raised
        has_lost_ticket = db.query(
            "SELECT COUNT(*) c FROM lost_items WHERE user_id=%s", (uid,), fetchone=True
        )["c"] > 0
        return render_template("matches.html", results=results, has_lost_ticket=has_lost_ticket)

    @app.route("/match/confirm", methods=["POST"])
    @login_required
    def confirm_match():
        uid = current_user_id()
        lost_id = int(request.form["lost_id"])
        found_id = int(request.form["found_id"])

        lost_item = db.query("SELECT * FROM lost_items WHERE lost_id=%s AND user_id=%s", (lost_id, uid), fetchone=True)
        if not lost_item or lost_item["status"] != "Lost":
            flash("You can only confirm matches for your own open lost item tickets.", "error")
            return redirect(url_for("matches"))

        found_item = db.query("SELECT * FROM found_items WHERE found_id=%s AND status='Found'", (found_id,), fetchone=True)
        if not found_item or not find_matches(lost_item, [found_item]):
            flash("This found item does not match your lost item's category and keywords.", "error")
            return redirect(url_for("matches"))

        db.execute("UPDATE lost_items SET status='Matched', matched_found_id=%s WHERE lost_id=%s", (found_id, lost_id))
        db.execute("UPDATE found_items SET status='Matched', matched_lost_id=%s WHERE found_id=%s", (lost_id, found_id))
        flash("Match confirmed. Chat is now active with the other party.", "success")
        return redirect(url_for("my_items"))

    # ---------------- Mark returned ----------------
    @app.route("/return/<kind>/<int:item_id>", methods=["POST"])
    @login_required
    def mark_returned(kind, item_id):
        uid = current_user_id()
        if kind == "lost":
            item = db.query("SELECT * FROM lost_items WHERE lost_id=%s", (item_id,), fetchone=True)
            if not item or item["user_id"] != uid:
                flash("Not authorized.", "error")
                return redirect(url_for("my_items"))
            db.execute("UPDATE lost_items SET status='Returned' WHERE lost_id=%s", (item_id,))
            if item["matched_found_id"]:
                db.execute("UPDATE found_items SET status='Returned' WHERE found_id=%s", (item["matched_found_id"],))
        else:
            item = db.query("SELECT * FROM found_items WHERE found_id=%s", (item_id,), fetchone=True)
            if not item or item["user_id"] != uid:
                flash("Not authorized.", "error")
                return redirect(url_for("my_items"))
            db.execute("UPDATE found_items SET status='Returned' WHERE found_id=%s", (item_id,))
            if item["matched_lost_id"]:
                db.execute("UPDATE lost_items SET status='Returned' WHERE lost_id=%s", (item["matched_lost_id"],))
        flash("Item marked as returned.", "success")
        return redirect(url_for("my_items"))

    # ---------------- Chat ----------------
    def _chat_participants(lost_id, found_id):
        lost_item = db.query("SELECT * FROM lost_items WHERE lost_id=%s", (lost_id,), fetchone=True)
        found_item = db.query("SELECT * FROM found_items WHERE found_id=%s", (found_id,), fetchone=True)
        return lost_item, found_item

    def _is_matched_chat_allowed(lost_item, found_item, uid, lost_id, found_id):
        if not lost_item or not found_item:
            return False, "Item pair not found."
        if uid not in (lost_item["user_id"], found_item["user_id"]):
            return False, "You are not part of this conversation."
        if (
            lost_item.get("matched_found_id") != found_id
            or found_item.get("matched_lost_id") != lost_id
            or lost_item.get("status") != "Matched"
            or found_item.get("status") != "Matched"
        ):
            return False, "Chat activates only after a match is confirmed."
        return True, None

    @app.route("/chat/<int:lost_id>/<int:found_id>")
    @login_required
    def chat_view(lost_id, found_id):
        uid = current_user_id()
        lost_item, found_item = _chat_participants(lost_id, found_id)
        ok, err = _is_matched_chat_allowed(lost_item, found_item, uid, lost_id, found_id)
        if not ok:
            flash(err, "error")
            return redirect(url_for("my_items"))
        other_id = found_item["user_id"] if uid == lost_item["user_id"] else lost_item["user_id"]
        other = db.query("SELECT name FROM users WHERE user_id=%s", (other_id,), fetchone=True)
        messages = db.query(
            "SELECT * FROM chats WHERE lost_id=%s AND found_id=%s ORDER BY sent_at ASC", (lost_id, found_id)
        )
        return render_template(
            "chat.html",
            lost_id=lost_id,
            found_id=found_id,
            messages=messages,
            other_name=other["name"] if other else "User",
            item_name=lost_item["item_name"],
            lost_item=lost_item,
            found_item=found_item,
        )

    @app.route("/chat/<int:lost_id>/<int:found_id>/send", methods=["POST"])
    @login_required
    def chat_send(lost_id, found_id):
        uid = current_user_id()
        lost_item, found_item = _chat_participants(lost_id, found_id)
        ok, err = _is_matched_chat_allowed(lost_item, found_item, uid, lost_id, found_id)
        if not ok:
            return jsonify({"error": err}), 403
        text = (request.form.get("message") or "").strip()
        if not text:
            return jsonify({"error": "empty message"}), 400
        receiver_id = found_item["user_id"] if uid == lost_item["user_id"] else lost_item["user_id"]
        db.execute(
            "INSERT INTO chats (sender_id,receiver_id,lost_id,found_id,message) VALUES (%s,%s,%s,%s,%s)",
            (uid, receiver_id, lost_id, found_id, text),
        )
        return jsonify({"ok": True})

    @app.route("/chat/<int:lost_id>/<int:found_id>/messages")
    @login_required
    def chat_messages(lost_id, found_id):
        uid = current_user_id()
        lost_item, found_item = _chat_participants(lost_id, found_id)
        ok, err = _is_matched_chat_allowed(lost_item, found_item, uid, lost_id, found_id)
        if not ok:
            return jsonify({"error": err}), 403
        messages = db.query(
            "SELECT sender_id, message, sent_at FROM chats WHERE lost_id=%s AND found_id=%s ORDER BY sent_at ASC",
            (lost_id, found_id),
        )
        out = [
            {
                "mine": m["sender_id"] == uid,
                "message": m["message"],
                "sent_at": m["sent_at"].strftime("%H:%M"),
            }
            for m in messages
        ]
        return jsonify(out)

    # ---------------- Complaints ----------------
    @app.route("/complaint/<kind>/<int:item_id>", methods=["GET", "POST"])
    @login_required
    def complaint(kind, item_id):
        uid = current_user_id()
        table = "lost_items" if kind == "lost" else "found_items"
        id_col = "lost_id" if kind == "lost" else "found_id"
        item = db.query(f"SELECT * FROM {table} WHERE {id_col}=%s", (item_id,), fetchone=True)
        if not item:
            flash("Item not found.", "error")
            return redirect(url_for("my_items"))

        if request.method == "POST":
            description = request.form["description"].strip()
            lost_id = item_id if kind == "lost" else None
            found_id = item_id if kind == "found" else None
            db.execute(
                "INSERT INTO complaints (user_id,lost_id,found_id,description) VALUES (%s,%s,%s,%s)",
                (uid, lost_id, found_id, description),
            )
            flash("Complaint submitted to the administrator.", "success")
            return redirect(url_for("my_items"))

        return render_template("complaint.html", item=item, kind=kind)

    # ---------------- Reviews ----------------
    @app.route("/review/<kind>/<int:item_id>", methods=["GET", "POST"])
    @login_required
    def review(kind, item_id):
        uid = current_user_id()
        table = "lost_items" if kind == "lost" else "found_items"
        id_col = "lost_id" if kind == "lost" else "found_id"
        item = db.query(f"SELECT * FROM {table} WHERE {id_col}=%s", (item_id,), fetchone=True)
        if not item or item["status"] != "Returned":
            flash("Reviews can only be left after an item is returned.", "error")
            return redirect(url_for("my_items"))

        if request.method == "POST":
            rating = int(request.form["rating"])
            comment = request.form.get("comment", "").strip()
            lost_id = item_id if kind == "lost" else None
            found_id = item_id if kind == "found" else None
            db.execute(
                "INSERT INTO reviews (reviewer_id,lost_id,found_id,rating,comment) VALUES (%s,%s,%s,%s,%s)",
                (uid, lost_id, found_id, rating, comment),
            )
            flash("Thanks — your review has been posted.", "success")
            return redirect(url_for("my_items"))

        return render_template("review.html", item=item, kind=kind)

    @app.route("/contact-admin", methods=["POST"])
    def contact_admin():
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()
        sender_email = request.form.get("email", "").strip()

        if not message:
            flash("Please enter a message for the administrator.", "error")
            return redirect(request.referrer or url_for("index"))

        full_text = f"[{subject}] {message}" if subject else message
        if session.get("user_type") == "user" and session.get("user_id"):
            db.execute(
                "INSERT INTO complaints (user_id, lost_id, found_id, description) VALUES (%s, NULL, NULL, %s)",
                (current_user_id(), full_text),
            )
            flash("Your message has been sent to the administrator desk.", "success")
        else:
            contact_note = f" ({sender_email})" if sender_email else ""
            flash(f"Thank you{contact_note} — your inquiry has been sent to admin@desk.edu.", "success")
        return redirect(request.referrer or url_for("index"))

    # ---------------- Admin ----------------
    @app.route("/admin")
    @admin_required
    def admin_dashboard():
        stats = {
            "total_users": db.query("SELECT COUNT(*) c FROM users", fetchone=True)["c"],
            "lost": db.query("SELECT COUNT(*) c FROM lost_items", fetchone=True)["c"],
            "found": db.query("SELECT COUNT(*) c FROM found_items", fetchone=True)["c"],
            "returned": db.query(
                "SELECT COUNT(*) c FROM lost_items WHERE status='Returned'", fetchone=True
            )["c"],
        }
        complaints = db.query(
            "SELECT c.*, u.name AS user_name, "
            "COALESCE(l.item_name, f.item_name, 'General Inquiry') AS item_name "
            "FROM complaints c "
            "JOIN users u ON u.user_id = c.user_id "
            "LEFT JOIN lost_items l ON l.lost_id = c.lost_id "
            "LEFT JOIN found_items f ON f.found_id = c.found_id "
            "ORDER BY c.created_at DESC"
        )
        if app.extensions.get("has_image_cols", True):
            try:
                awaiting = db.query(
                    "SELECT l.lost_id, l.item_name, l.category, l.status, l.image_path AS lost_image, "
                    "f.found_id, f.item_name AS found_item_name, f.image_path AS found_image "
                    "FROM lost_items l JOIN found_items f ON f.found_id = l.matched_found_id "
                    "WHERE l.status='Matched'"
                )
            except Exception:
                awaiting = db.query(
                    "SELECT l.lost_id, l.item_name, l.category, l.status, NULL AS lost_image, "
                    "f.found_id, f.item_name AS found_item_name, NULL AS found_image "
                    "FROM lost_items l JOIN found_items f ON f.found_id = l.matched_found_id "
                    "WHERE l.status='Matched'"
                )
        else:
            awaiting = db.query(
                "SELECT l.lost_id, l.item_name, l.category, l.status, NULL AS lost_image, "
                "f.found_id, f.item_name AS found_item_name, NULL AS found_image "
                "FROM lost_items l JOIN found_items f ON f.found_id = l.matched_found_id "
                "WHERE l.status='Matched'"
            )
        users = db.query(
            "SELECT u.user_id, u.name, u.email, u.phone, u.address, "
            "COALESCE(u.status, 'Active') AS status, u.created_at, "
            "(SELECT COUNT(*) FROM lost_items l WHERE l.user_id = u.user_id) AS lost_count, "
            "(SELECT COUNT(*) FROM found_items f WHERE f.user_id = u.user_id) AS found_count "
            "FROM users u ORDER BY u.created_at DESC"
        )
        return render_template(
            "admin.html",
            stats=stats,
            users=users,
            complaints=complaints,
            awaiting=awaiting,
        )

    @app.route("/admin/user/create", methods=["POST"])
    @admin_required
    def admin_create_user():
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        password = request.form.get("password", "")
        if not name or not email or not password:
            flash("Name, email, and password are required to add a user.", "error")
            return redirect(url_for("admin_dashboard"))
        existing = db.query("SELECT user_id FROM users WHERE email=%s", (email,), fetchone=True)
        if existing:
            flash("A user with that email already exists.", "error")
            return redirect(url_for("admin_dashboard"))
        db.execute(
            "INSERT INTO users (name, email, password, phone, address, status) VALUES (%s,%s,%s,%s,%s,'Active')",
            (name, email, generate_password_hash(password), phone, address),
        )
        flash(f"User {name} created.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/user/<int:user_id>/toggle-status", methods=["POST"])
    @admin_required
    def admin_toggle_user(user_id):
        user = db.query("SELECT user_id, name, COALESCE(status, 'Active') AS status FROM users WHERE user_id=%s", (user_id,), fetchone=True)
        if not user:
            flash("User not found.", "error")
            return redirect(url_for("admin_dashboard"))
        new_status = "Suspended" if user["status"] == "Active" else "Active"
        db.execute("UPDATE users SET status=%s WHERE user_id=%s", (new_status, user_id))
        flash(f"{user['name']} is now {new_status}.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/user/<int:user_id>/edit", methods=["POST"])
    @admin_required
    def admin_edit_user(user_id):
        user = db.query("SELECT user_id FROM users WHERE user_id=%s", (user_id,), fetchone=True)
        if not user:
            flash("User not found.", "error")
            return redirect(url_for("admin_dashboard"))
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        new_password = request.form.get("password", "").strip()
        if not name:
            flash("Name cannot be empty.", "error")
            return redirect(url_for("admin_dashboard"))
        if new_password:
            db.execute(
                "UPDATE users SET name=%s, phone=%s, address=%s, password=%s WHERE user_id=%s",
                (name, phone, address, generate_password_hash(new_password), user_id),
            )
        else:
            db.execute(
                "UPDATE users SET name=%s, phone=%s, address=%s WHERE user_id=%s",
                (name, phone, address, user_id),
            )
        flash("User details updated.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/user/<int:user_id>/delete", methods=["POST"])
    @admin_required
    def admin_delete_user(user_id):
        user = db.query("SELECT user_id, name FROM users WHERE user_id=%s", (user_id,), fetchone=True)
        if not user:
            flash("User not found.", "error")
            return redirect(url_for("admin_dashboard"))
        # Cleanly unlink any cross-user matched references before deleting
        db.execute(
            "UPDATE found_items SET status='Found', matched_lost_id=NULL "
            "WHERE matched_lost_id IN (SELECT lost_id FROM lost_items WHERE user_id=%s)",
            (user_id,),
        )
        db.execute(
            "UPDATE lost_items SET status='Lost', matched_found_id=NULL "
            "WHERE matched_found_id IN (SELECT found_id FROM found_items WHERE user_id=%s)",
            (user_id,),
        )
        db.execute("DELETE FROM users WHERE user_id=%s", (user_id,))
        flash(f"User {user['name']} deleted.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/complaint/<int:complaint_id>/resolve", methods=["POST"])
    @admin_required
    def resolve_complaint(complaint_id):
        db.execute("UPDATE complaints SET status='Resolved' WHERE complaint_id=%s", (complaint_id,))
        flash("Complaint marked as resolved.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/return", methods=["POST"])
    @admin_required
    def admin_force_return():
        lost_id = int(request.form["lost_id"])
        found_id = int(request.form["found_id"])
        db.execute("UPDATE lost_items SET status='Returned' WHERE lost_id=%s", (lost_id,))
        db.execute("UPDATE found_items SET status='Returned' WHERE found_id=%s", (found_id,))
        flash("Handover verified and item marked as returned.", "success")
        return redirect(url_for("admin_dashboard"))


# ---------------------------------------------------------------------------
# CLI: flask create-admin
# ---------------------------------------------------------------------------
def register_cli(app):
    @app.cli.command("create-admin")
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def create_admin(name, email, password):
        """Create an administrator account: flask create-admin"""
        with app.app_context():
            existing = db.query("SELECT admin_id FROM admin WHERE email=%s", (email,), fetchone=True)
            if existing:
                click.echo("An admin with that email already exists.")
                return
            db.execute(
                "INSERT INTO admin (name,email,password) VALUES (%s,%s,%s)",
                (name, email, generate_password_hash(password)),
            )
            click.echo(f"Admin account created for {email}.")

    @app.cli.command("seed-demo")
    def seed_demo_command():
        """Ensure the default administrator account exists: flask seed-demo"""
        from seed import seed_all
        res = seed_all()
        click.echo(f"Seed complete: {res}")


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
