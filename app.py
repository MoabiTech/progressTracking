from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import date, datetime
import sqlite3, os

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get(
    "DATABASE_PATH",
    os.path.join(APP_DIR, "progress_tracking.db")
)
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")

DEFAULT_PASSWORD = "123123"
DEFAULT_USERS = [
    ("letumandombe@gmail.com", "member"),
    ("nnehenglihaelo08@gmail.com", "member"),
    ("mathopetsepo6@gmail.com", "member"),
    ("molupetsepo254@gmail.com", "member"),
    ("letumamazama@gmail.com", "member"),
    ("letsekashabe@gmail.com", "member"),
    ("nkebepeter17@gmail.com", "member"),
    ("bohlokoacharles88@gmail.com", "member"),
    ("moabitech@gmail.com", "admin"),
]

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','member')),
            must_change_password INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            unit_cost REAL NOT NULL DEFAULT 0 CHECK(unit_cost >= 0),
            unit_price REAL NOT NULL CHECK(unit_price >= 0),
            sold_on TEXT NOT NULL,
            notes TEXT DEFAULT '',
            created_by INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(created_by) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS discussions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            message TEXT NOT NULL,
            created_by INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(created_by) REFERENCES users(id)
        );
        """)
        count = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            for email, role in DEFAULT_USERS:
                con.execute(
                    "INSERT INTO users(email,password_hash,role,must_change_password) VALUES(?,?,?,1)",
                    (email.lower(), generate_password_hash(DEFAULT_PASSWORD), role)
                )

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def current_user():
    if "user_id" not in session:
        return None
    with db() as con:
        return con.execute("SELECT id,email,role,must_change_password FROM users WHERE id=?", (session["user_id"],)).fetchone()

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user or user["role"] != "admin":
            flash("Administrator access is required.", "error")
            return redirect(url_for("dashboard"))
        return fn(*args, **kwargs)
    return wrapped

@app.before_request
def require_password_change():
    endpoint = request.endpoint
    if "user_id" in session and endpoint not in ("change_password", "logout", "static"):
        user = current_user()
        if user and user["must_change_password"]:
            return redirect(url_for("change_password"))

@app.route("/")
def home():
    return redirect(url_for("dashboard" if "user_id" in session else "login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("change_password" if user["must_change_password"] else "dashboard"))
        flash("Email or password is incorrect.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        new = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        if len(new) < 8:
            flash("Use at least 8 characters for your new password.", "error")
        elif new != confirm:
            flash("The passwords do not match.", "error")
        else:
            with db() as con:
                con.execute("UPDATE users SET password_hash=?, must_change_password=0 WHERE id=?",
                            (generate_password_hash(new), session["user_id"]))
            flash("Password changed successfully.", "success")
            return redirect(url_for("dashboard"))
    return render_template("change_password.html")

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    selected_day = request.args.get("day") or date.today().isoformat()
    with db() as con:
        totals = con.execute("""
            SELECT COALESCE(SUM(quantity),0) AS units,
                   COALESCE(SUM(quantity*unit_price),0) AS revenue,
                   COALESCE(SUM(quantity*unit_cost),0) AS costs,
                   COALESCE(SUM(quantity*(unit_price-unit_cost)),0) AS profit
            FROM sales WHERE sold_on=?
        """, (selected_day,)).fetchone()
        recent = con.execute("""
            SELECT s.*, u.email AS creator FROM sales s JOIN users u ON u.id=s.created_by
            ORDER BY sold_on DESC, s.id DESC LIMIT 12
        """).fetchall()
        best = con.execute("""
            SELECT item_name, SUM(quantity) AS units, SUM(quantity*unit_price) AS revenue
            FROM sales WHERE sold_on=? GROUP BY item_name ORDER BY units DESC LIMIT 5
        """, (selected_day,)).fetchall()
    return render_template("dashboard.html", user=user, day=selected_day, totals=totals, recent=recent, best=best)

@app.route("/sales", methods=["GET", "POST"])
@login_required
def sales():
    if request.method == "POST":
        item = request.form.get("item_name", "").strip()
        try:
            qty = int(request.form.get("quantity", "0"))
            cost = float(request.form.get("unit_cost", "0"))
            price = float(request.form.get("unit_price", "0"))
            sold_on = request.form.get("sold_on") or date.today().isoformat()
            datetime.strptime(sold_on, "%Y-%m-%d")
            if not item or qty <= 0 or cost < 0 or price < 0:
                raise ValueError()
        except ValueError:
            flash("Enter a valid item, positive quantity, date, and non-negative prices/costs.", "error")
            return redirect(url_for("sales"))
        with db() as con:
            con.execute("""INSERT INTO sales(item_name,quantity,unit_cost,unit_price,sold_on,notes,created_by)
                           VALUES(?,?,?,?,?,?,?)""",
                        (item, qty, cost, price, sold_on, request.form.get("notes","").strip(), session["user_id"]))
        flash("Sales record saved.", "success")
        return redirect(url_for("sales"))
    with db() as con:
        records = con.execute("""SELECT s.*,u.email AS creator FROM sales s JOIN users u ON u.id=s.created_by
                                 ORDER BY sold_on DESC,s.id DESC""").fetchall()
    return render_template("sales.html", user=current_user(), records=records, today=date.today().isoformat())

@app.route("/sales/delete/<int:sale_id>", methods=["POST"])
@login_required
def delete_sale(sale_id):
    with db() as con:
        sale = con.execute("SELECT created_by FROM sales WHERE id=?", (sale_id,)).fetchone()
        user = current_user()
        if sale and (sale["created_by"] == session["user_id"] or user["role"] == "admin"):
            con.execute("DELETE FROM sales WHERE id=?", (sale_id,))
            flash("Sales record deleted.", "success")
        else:
            flash("You can delete only your own records (unless you are the administrator).", "error")
    return redirect(url_for("sales"))

@app.route("/reports")
@login_required
def reports():
    start = request.args.get("start") or date.today().replace(day=1).isoformat()
    end = request.args.get("end") or date.today().isoformat()
    with db() as con:
        rows = con.execute("""
            SELECT sold_on, SUM(quantity) AS units, SUM(quantity*unit_price) AS revenue,
                   SUM(quantity*unit_cost) AS costs, SUM(quantity*(unit_price-unit_cost)) AS profit
            FROM sales WHERE sold_on BETWEEN ? AND ? GROUP BY sold_on ORDER BY sold_on DESC
        """, (start,end)).fetchall()
    return render_template("reports.html", user=current_user(), rows=rows, start=start, end=end)

@app.route("/discussion", methods=["GET", "POST"])
@login_required
def discussion():
    if request.method == "POST":
        subject = request.form.get("subject","").strip()
        message = request.form.get("message","").strip()
        if subject and message:
            with db() as con:
                con.execute("INSERT INTO discussions(subject,message,created_by) VALUES(?,?,?)",
                            (subject,message,session["user_id"]))
            flash("Suggestion posted.", "success")
        else:
            flash("Enter both a subject and a message.", "error")
        return redirect(url_for("discussion"))
    with db() as con:
        posts = con.execute("""SELECT d.*,u.email FROM discussions d JOIN users u ON u.id=d.created_by
                               ORDER BY d.id DESC""").fetchall()
    return render_template("discussion.html", user=current_user(), posts=posts)

@app.route("/members", methods=["GET", "POST"])
@admin_required
def members():
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        role = request.form.get("role","member")
        if "@" not in email or role not in ("admin","member"):
            flash("Enter a valid email and role.", "error")
        else:
            try:
                with db() as con:
                    con.execute("INSERT INTO users(email,password_hash,role,must_change_password) VALUES(?,?,?,1)",
                                (email,generate_password_hash(DEFAULT_PASSWORD),role))
                flash(f"{email} added. Temporary password: {DEFAULT_PASSWORD}. They must change it at first login.", "success")
            except sqlite3.IntegrityError:
                flash("That email address already exists.", "error")
        return redirect(url_for("members"))
    with db() as con:
        people = con.execute("SELECT id,email,role,created_at FROM users ORDER BY role DESC,email").fetchall()
    return render_template("members.html", user=current_user(), people=people)

@app.route("/members/delete/<int:user_id>", methods=["POST"])
@admin_required
def delete_member(user_id):
    if user_id == session["user_id"]:
        flash("You cannot delete your own administrator account.", "error")
    else:
        with db() as con:
            target = con.execute("SELECT email FROM users WHERE id=?", (user_id,)).fetchone()
            if target:
                con.execute("DELETE FROM users WHERE id=?", (user_id,))
                flash(f"Deleted {target['email']}. Their historical sales/discussion records remain protected from accidental deletion only if retained in the database.", "success")
    return redirect(url_for("members"))

@app.context_processor
def inject_globals():
    return {"current_user": current_user()}

init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)