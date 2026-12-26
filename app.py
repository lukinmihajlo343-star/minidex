import os
import secrets
import sqlite3
from pathlib import Path
from urllib.parse import quote

from flask import Flask, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "minidex.db"
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", secrets.token_hex(32))
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")
VIBER_NUMBER = "381615126342"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    if not ADMIN_PASSWORD:
        raise RuntimeError("Set the ADMIN_PASSWORD environment variable before starting Minidex.")
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            price REAL NOT NULL,
            image TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS admin (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            password_hash TEXT NOT NULL
        );
        """
    )
    row = db.execute("SELECT password_hash FROM admin WHERE id = 1").fetchone()
    if row is None:
        db.execute(
            "INSERT INTO admin (id, password_hash) VALUES (1, ?)",
            (generate_password_hash(ADMIN_PASSWORD),),
        )
    db.commit()


@app.before_request
def prepare_database():
    init_db()


def is_admin():
    return session.get("admin") is True


@app.context_processor
def inject_admin():
    return {"is_admin": is_admin()}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def index():
    products = get_db().execute(
        "SELECT * FROM products ORDER BY created_at DESC"
    ).fetchall()
    return render_template("index.html", products=products)


@app.route("/product/<int:product_id>")
def product(product_id):
    item = get_db().execute(
        "SELECT * FROM products WHERE id = ?", (product_id,)
    ).fetchone()
    if item is None:
        return redirect(url_for("index"))
    return render_template("product.html", product=item)


@app.route("/admin/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        row = get_db().execute(
            "SELECT password_hash FROM admin WHERE id = 1"
        ).fetchone()
        if row and check_password_hash(row["password_hash"], request.form.get("password", "")):
            session["admin"] = True
            return redirect(url_for("admin"))
        error = "Pogrešna lozinka."
    return render_template("login.html", error=error)


@app.route("/admin/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/admin")
def admin():
    if not is_admin():
        return redirect(url_for("login"))
    products = get_db().execute(
        "SELECT * FROM products ORDER BY created_at DESC"
    ).fetchall()
    return render_template("admin.html", products=products)


@app.route("/admin/product", methods=["POST"])
def add_product():
    if not is_admin():
        return redirect(url_for("login"))

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    price = request.form.get("price", "").strip()
    image = request.files.get("image")

    if not name or not description or not price or image is None or image.filename == "":
        return redirect(url_for("admin"))
    if not allowed_file(image.filename):
        return redirect(url_for("admin"))

    try:
        price_value = float(price.replace(",", "."))
    except ValueError:
        return redirect(url_for("admin"))

    filename = f"{secrets.token_hex(8)}_{secure_filename(image.filename)}"
    image.save(app.config["UPLOAD_FOLDER"] / filename)
    get_db().execute(
        "INSERT INTO products (name, description, price, image) VALUES (?, ?, ?, ?)",
        (name, description, price_value, filename),
    )
    get_db().commit()
    return redirect(url_for("admin"))


@app.route("/admin/product/<int:product_id>/delete", methods=["POST"])
def delete_product(product_id):
    if not is_admin():
        return redirect(url_for("login"))
    row = get_db().execute(
        "SELECT image FROM products WHERE id = ?", (product_id,)
    ).fetchone()
    if row:
        image_path = app.config["UPLOAD_FOLDER"] / row["image"]
        if image_path.exists():
            image_path.unlink()
        get_db().execute("DELETE FROM products WHERE id = ?", (product_id,))
        get_db().commit()
    return redirect(url_for("admin"))


@app.route("/order/<int:product_id>", methods=["POST"])
def order(product_id):
    item = get_db().execute(
        "SELECT * FROM products WHERE id = ?", (product_id,)
    ).fetchone()
    if item is None:
        return redirect(url_for("index"))

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    city = request.form.get("city", "").strip()
    street = request.form.get("street", "").strip()
    house = request.form.get("house", "").strip()
    phone = request.form.get("phone", "").strip()

    message = (
        "Nova porudžbina — Minidex\n"
        f"Proizvod: {item['name']}\n"
        f"Cena: {item['price']:.2f} RSD\n"
        f"Ime i prezime: {name}\n"
        f"Gmail/e-mail: {email}\n"
        f"Grad: {city}\n"
        f"Ulica: {street}\n"
        f"Broj kuće/stana: {house}\n"
        f"Telefon kupca: {phone}"
    )
    viber_url = f"viber://chat?number=%2B{VIBER_NUMBER}&text={quote(message)}"
    return redirect(viber_url)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
