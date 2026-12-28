import os
import re
import json
import uuid
import hashlib
import secrets
import smtplib
from email.message import EmailMessage
from functools import wraps
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import mysql.connector
from dotenv import load_dotenv
from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from werkzeug.utils import secure_filename
from product_catalog import PRODUCTS as LEGACY_PRODUCTS

load_dotenv()

# ---------------- FLASK CONFIGURATION ----------------
app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")

MAIN_CATEGORIES = ["Flowers", "Candles", "Bouquets"]

AVAILABILITY_REASON_EXAMPLES = [
    "Temporarily unavailable due to lack of materials.",
    "Product is out of stock.",
    "Seasonal product.",
    "Product is being redesigned.",
    "Product is available again.",
    "Production temporarily stopped.",
    "Product quality inspection in progress."
]

MEANINGLESS_REASONS = {
    "na", "n/a", "none", "nil", "null", "no", "yes", "ok", "okay",
    "test", "testing", "abc", "xyz", "idk", "asdf", "temp", "reason",
    "update", "change", "changed", "dot", "dash", "blank", "empty"
}


def validate_availability_reason(reason):
    """Validate that a seller entered a meaningful enable/disable reason."""
    cleaned = " ".join((reason or "").split())

    if not cleaned:
        return None, "Please enter a valid reason before confirming."

    if len(cleaned) < 5:
        return None, "Reason must be at least 5 characters long."

    if len(cleaned) > 500:
        return None, "Reason cannot exceed 500 characters."

    if cleaned.lower().strip(".!?,;:-_") in MEANINGLESS_REASONS:
        return None, "Please provide a clear, meaningful reason."

    letter_count = len(re.findall(r"[A-Za-z]", cleaned))
    if letter_count < 3:
        return None, "Reason must contain a meaningful explanation using words."

    return cleaned, None


def hash_reset_token(raw_token):
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def get_client_ip():
    forwarded_for = request.headers.get("X-Forwarded-For", "").strip()
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()[:45]
    return (request.remote_addr or "")[:45]


def send_password_reset_email(recipient_email, recipient_name, otp, reset_url):
    """Send password reset link and 6-digit OTP via Gmail SMTP env vars."""
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user).strip()

    if not smtp_user or not smtp_password:
        app.logger.error(
            "SMTP credentials (SMTP_USER / SMTP_PASSWORD) are not configured."
        )
        return False

    display_name = recipient_name or "Customer"

    msg = EmailMessage()
    msg["Subject"] = "Bloom & Glow - Password Reset Link & OTP"
    msg["From"] = f"Bloom & Glow <{smtp_from}>"
    msg["To"] = recipient_email

    plain_body = (
        f"Hello {display_name},\n\n"
        "We received a request to reset your Bloom & Glow account password.\n\n"
        f"Your 6-digit OTP: {otp}\n"
        f"Reset Password Link: {reset_url}\n\n"
        "This link and OTP will expire in 15 minutes and can only be used once.\n"
        "For your security, you have a maximum of 5 OTP attempts.\n\n"
        "If you did not request a password reset, you can safely ignore this email.\n\n"
        "With love,\nBloom & Glow"
    )

    html_body = f"""
    <div style="font-family: Georgia, serif; background: #fffaf7; padding: 28px; color: #684c4c;">
        <div style="max-width: 520px; margin: auto; background: #ffffff; padding: 30px; border-radius: 18px; border: 1px solid #efd6dd;">
            <h2 style="color: #b75d78; margin-top: 0; text-align: center;">Bloom &amp; Glow 🌷</h2>
            <p>Hello <strong>{display_name}</strong>,</p>
            <p>We received a request to reset your Bloom &amp; Glow password. Use the secure link and 6-digit OTP below to choose a new password:</p>
            <div style="background: #fce9ee; border-radius: 12px; padding: 16px; text-align: center; margin: 20px 0;">
                <p style="margin: 0 0 6px; font-size: 13px; color: #93445f;">Your 6-Digit OTP</p>
                <p style="margin: 0; font-size: 30px; letter-spacing: 8px; font-weight: bold; color: #b75d78;">{otp}</p>
            </div>
            <p style="text-align: center; margin: 24px 0;">
                <a href="{reset_url}" style="display: inline-block; background: #bd6c85; color: #ffffff; text-decoration: none; padding: 13px 26px; border-radius: 25px; font-size: 15px;">
                    Reset My Password
                </a>
            </p>
            <p style="font-size: 13px; color: #806d70; word-break: break-all;">
                If the button does not work, copy and open this link:<br>
                <a href="{reset_url}" style="color: #b75d78;">{reset_url}</a>
            </p>
            <p style="font-size: 13px; color: #806d70;">
                This link and OTP expire in <strong>15 minutes</strong>, can only be used once, and allow up to <strong>5 OTP attempts</strong>.
            </p>
            <p style="font-size: 13px; color: #806d70;">
                If you did not request this reset, please ignore this email. Your account remains safe.
            </p>
        </div>
    </div>
    """

    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=15) as server:
                server.login(smtp_user, smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(smtp_user, smtp_password)
                server.send_message(msg)
        return True
    except Exception:
        app.logger.exception("Failed to send password reset email")
        return False


def build_legacy_category_maps():
    name_map = {}
    image_map = {}
    for key, info in LEGACY_PRODUCTS.items():
        if key.startswith("flower-"):
            cat = "Flowers"
        elif key.startswith("candle-"):
            cat = "Candles"
        elif key.startswith("bouquet-"):
            cat = "Bouquets"
        else:
            continue
        name_map[info["name"].strip().lower()] = cat
        image_map[info["image"].strip().lower()] = cat
    return name_map, image_map


LEGACY_NAME_CATEGORY_MAP, LEGACY_IMAGE_CATEGORY_MAP = build_legacy_category_maps()


def resolve_item_category(product_name, product_image, db_name_map, db_image_map):
    """Map an order item to Flowers, Candles, or Bouquets without modifying order_items."""
    norm_name = (product_name or "").strip().lower()
    norm_image = (product_image or "").strip().lower()

    if norm_name in db_name_map:
        return db_name_map[norm_name]

    if norm_image and norm_image in db_image_map:
        return db_image_map[norm_image]

    if norm_name in LEGACY_NAME_CATEGORY_MAP:
        return LEGACY_NAME_CATEGORY_MAP[norm_name]

    if norm_image in LEGACY_IMAGE_CATEGORY_MAP:
        return LEGACY_IMAGE_CATEGORY_MAP[norm_image]

    # Filename prefix fallback for legacy catalog images
    filename = norm_image.rsplit("/", 1)[-1]
    if filename.startswith("ca"):
        return "Candles"
    if filename.startswith("bo"):
        return "Bouquets"
    if "bouquet" in norm_name:
        return "Bouquets"
    if "candle" in norm_name:
        return "Candles"
    if "flower" in norm_name or "rose" in norm_name or "lily" in norm_name or "daisy" in norm_name or "tulip" in norm_name or "blossom" in norm_name:
        return "Flowers"

    return "Other"

# ---------------- PRODUCT IMAGE UPLOAD CONFIGURATION ----------------

UPLOAD_FOLDER = os.path.join(
    app.static_folder,
    "uploads",
    "products"
)

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_image(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS
    )


# ---------------- ORDER PHOTO UPLOAD CONFIGURATION ----------------

ORDER_UPLOAD_FOLDER = os.path.join(
    app.static_folder,
    "uploads",
    "orders"
)

ORDER_ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

os.makedirs(ORDER_UPLOAD_FOLDER, exist_ok=True)

ORDER_STAGES = [
    "Pending",
    "Items Created",
    "Customized",
    "Photo Sent",
    "Packed",
    "Sent",
    "Completed"
]


def allowed_order_image(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ORDER_ALLOWED_EXTENSIONS
    )

# ---------------- DATABASE CONNECTION ----------------
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "db"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME", "bloom_glow")
    )
# ---------------- SELLER AUTHENTICATION ----------------
def seller_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        wants_json = (
            request.is_json
            or request.headers.get("X-Requested-With") == "XMLHttpRequest"
            or "application/json" in request.headers.get("Accept", "")
        )

        if not session.get("user_id"):
            if wants_json:
                return jsonify({
                    "success": False,
                    "message": "Please sign in with your seller account."
                }), 401
            flash("Please sign in with your seller account.")
            return redirect(url_for("login"))

        if session.get("role") != "seller":
            if wants_json:
                return jsonify({
                    "success": False,
                    "message": "Access denied. Seller account required."
                }), 403
            flash("Access denied. Seller account required.")
            return redirect(url_for("home"))

        return function(*args, **kwargs)

    return wrapper


# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

        finally:
            cursor.close()
            connection.close()

        if user and check_password_hash(
            user["password_hash"], password
        ):

            session.clear()

            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]

            flash("Login successful!")

            if user["role"] == "seller":
                return redirect(url_for("home"))

            next_page = request.form.get("next", "")

            if next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)

            return redirect(url_for("home"))

        flash("Invalid email or password.")

    next_page = request.args.get("next", "")

    return render_template(
        "login.html",
        next_page=next_page
    )


# ---------------- SYNC CART USING DATABASE PRICES ----------------

@app.route("/sync-cart", methods=["POST"])
def sync_cart():

    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please log in."
        }), 401

    if session.get("role") != "customer":
        return jsonify({
            "success": False,
            "message": "Customer account required."
        }), 403

    data = request.get_json(silent=True) or {}
    items = data.get("cart", [])

    if not isinstance(items, list) or not items:
        return jsonify({
            "success": False,
            "message": "Your cart is empty."
        }), 400

    quantities = {}

    try:
        for item in items:

            if not isinstance(item, dict):
                raise ValueError()

            product_id = int(item.get("product_id"))
            quantity = int(item.get("quantity"))

            if product_id < 1 or quantity < 1:
                raise ValueError()

            quantities[product_id] = (
                quantities.get(product_id, 0) + quantity
            )

    except (TypeError, ValueError, AttributeError):
        return jsonify({
            "success": False,
            "message": "Invalid cart information."
        }), 400

    if len(quantities) > 100:
        return jsonify({
            "success": False,
            "message": "Too many products in your cart."
        }), 400

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    clean_cart = []

    try:
        for product_id, quantity in quantities.items():

            cursor.execute("""
                SELECT id, name, price, image, stock
                FROM products
                WHERE id = %s
                  AND is_active = 1
            """, (product_id,))

            product = cursor.fetchone()

            if not product:
                return jsonify({
                    "success": False,
                    "message": "A product is no longer available."
                }), 400

            if quantity > product["stock"]:
                return jsonify({
                    "success": False,
                    "message": (
                        f"Only {product['stock']} units of "
                        f"{product['name']} are available."
                    )
                }), 400

            image_url = (
                url_for("static", filename=product["image"])
                if product["image"]
                else ""
            )

            clean_cart.append({
                "product_id": product["id"],
                "name": product["name"],
                "price": float(product["price"]),
                "image": image_url,
                "quantity": quantity
            })

        session["cart"] = clean_cart

        return jsonify({
            "success": True,
            "message": "Cart verified using current product prices."
        })

    except Exception:
        app.logger.exception("Cart synchronization failed")

        return jsonify({
            "success": False,
            "message": "Unable to verify your cart."
        }), 500

    finally:
        cursor.close()
        connection.close()

# ---------------- SIGNUP ----------------

@app.route("/signup", methods=["GET", "POST"])
def signup():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill in all fields.")
            return redirect(url_for("signup"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("signup"))

        password_hash = generate_password_hash(password)

        connection = get_db_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                INSERT INTO users
                (name, email, password_hash, role)
                VALUES (%s, %s, %s, 'customer')
            """, (name, email, password_hash))

            connection.commit()

            flash("Account created successfully! Please sign in.")
            return redirect(url_for("login"))

        except mysql.connector.IntegrityError:
            flash("This email is already registered.")

        finally:
            cursor.close()
            connection.close()

    return render_template("signup.html")


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():

    session.clear()

    flash("You have successfully signed out.")

    return redirect(url_for("home"))


# ---------------- SELLER REQUESTS ----------------

@app.route("/seller-requests")
@seller_required
def seller_requests():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT *
            FROM seller_requests
            ORDER BY id DESC
        """)

        requests_list = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "seller_requests.html",
        requests=requests_list
    )

# ---------------- GET FULL ADDRESS FROM GPS ----------------

@app.route("/reverse-geocode", methods=["POST"])
def reverse_geocode():

    data = request.get_json(silent=True) or {}

    try:
        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))

        if not (-90 <= latitude <= 90):
            raise ValueError("Invalid latitude")

        if not (-180 <= longitude <= 180):
            raise ValueError("Invalid longitude")

    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "Invalid GPS coordinates."
        }), 400

    params = urlencode({
        "format": "jsonv2",
        "lat": latitude,
        "lon": longitude,
        "addressdetails": 1
    })

    url = "https://nominatim.openstreetmap.org/reverse?" + params

    req = Request(
        url,
        headers={
            "User-Agent": "BloomAndGlowStore/1.0"
        }
    )

    try:
        with urlopen(req, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))

        full_address = result.get("display_name")

        if not full_address:
            return jsonify({
                "success": False,
                "message": "No address was found for this location."
            }), 404

        return jsonify({
            "success": True,
            "full_address": full_address,
            "latitude": latitude,
            "longitude": longitude
        })

    except Exception as error:
        app.logger.error("Reverse geocoding failed: %s", error)

        return jsonify({
            "success": False,
            "message": "Unable to find the address. Please enter it manually."
        }), 502
    
# ---------------- HOME PAGE ----------------

@app.route("/")
def home():
    return render_template("index.html")


# ---------------- DYNAMIC PRODUCT PAGES ----------------
def get_products_by_category(category):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT *
            FROM products
            WHERE category = %s
              AND is_active = 1
            ORDER BY id
        """, (category,))

        products = cursor.fetchall()
    finally:
        cursor.close()
        connection.close()

    return products

@app.route("/flowers")
def flowers():

    products = get_products_by_category("Flowers")

    return render_template(
        "flowers.html",
        products=products
    )


@app.route("/candles")
def candles():

    products = get_products_by_category("Candles")

    return render_template(
        "candles.html",
        products=products
    )


@app.route("/bouquets")
def bouquets():

    products = get_products_by_category("Bouquets")

    return render_template(
        "Bouquets.html",
        products=products
    )


# ---------------- SELLER PRODUCT MANAGEMENT ----------------

@app.route("/seller-products")
@seller_required
def seller_dashboard():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    history_by_product = {}

    try:
        cursor.execute("""
            SELECT
                p.*,
                u.name AS availability_updated_by_name
            FROM products p
            LEFT JOIN users u
                ON u.id = p.availability_updated_by
            ORDER BY
                CASE
                    WHEN p.category = 'Flowers' THEN 1
                    WHEN p.category = 'Candles' THEN 2
                    WHEN p.category = 'Bouquets' THEN 3
                    ELSE 4
                END,
                p.id DESC
        """)

        products = cursor.fetchall()

        cursor.execute("""
            SELECT
                h.*,
                u.name AS seller_name
            FROM product_availability_history h
            LEFT JOIN users u
                ON u.id = h.seller_id
            ORDER BY h.changed_at DESC, h.id DESC
        """)

        for row in cursor.fetchall():
            history_by_product.setdefault(row["product_id"], []).append(row)

    finally:
        cursor.close()
        connection.close()

    active_tab = request.args.get("tab", "flowers").lower()
    if active_tab not in ("flowers", "candles", "bouquets"):
        active_tab = "flowers"

    return render_template(
        "seller_dashboard.html",
        products=products,
        history_by_product=history_by_product,
        reason_examples=AVAILABILITY_REASON_EXAMPLES,
        active_tab=active_tab
    )


@app.route("/seller-products/add", methods=["POST"])
@seller_required
def add_product():

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    category = request.form.get("category", "").strip()

    try:
        price = float(request.form.get("price", "0"))
        stock = int(request.form.get("stock", "0"))
    except (TypeError, ValueError):
        flash("Enter a valid price and stock quantity.")
        return redirect(url_for("seller_dashboard"))

    if (
        not name or category not in ["Flowers", "Candles", "Bouquets"]
        or price < 0 or stock < 0
    ):
        flash("Please enter valid product details.")
        return redirect(url_for("seller_dashboard"))

    image_file = request.files.get("image")
    image_path = None

    if image_file and image_file.filename:

        if not allowed_image(image_file.filename):
            flash("Only PNG, JPG, JPEG and WEBP images are allowed.")
            return redirect(url_for("seller_dashboard"))

        extension = secure_filename(
            image_file.filename
        ).rsplit(".", 1)[1].lower()

        filename = f"{uuid.uuid4().hex}.{extension}"

        image_file.save(
            os.path.join(UPLOAD_FOLDER, filename)
        )

        image_path = f"uploads/products/{filename}"

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO products
            (name, description, category, price, image, stock, is_active)
            VALUES (%s, %s, %s, %s, %s, %s, 1)
        """, (
            name,
            description,
            category,
            price,
            image_path,
            stock
        ))

        connection.commit()
        flash("Product added successfully!")

    except Exception:
        connection.rollback()
        app.logger.exception("Could not add product")
        flash("Unable to add product. Please try again.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("seller_dashboard"))


@app.route("/seller-products/edit/<int:product_id>", methods=["POST"])
@seller_required
def edit_product(product_id):

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    category = request.form.get("category", "").strip()

    try:
        price = float(request.form.get("price", "0"))
        stock = int(request.form.get("stock", "0"))
    except (TypeError, ValueError):
        flash("Enter a valid price and stock quantity.")
        return redirect(url_for("seller_dashboard"))

    if (
        not name
        or category not in ["Flowers", "Candles", "Bouquets"]
        or price < 0
        or stock < 0
    ):
        flash("Please enter valid product details.")
        return redirect(url_for("seller_dashboard"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT image FROM products WHERE id = %s",
            (product_id,)
        )
        existing = cursor.fetchone()

        if not existing:
            flash("Product not found.")
            return redirect(url_for("seller_dashboard"))

        image_path = existing["image"]
        image_file = request.files.get("image")

        if image_file and image_file.filename:

            if not allowed_image(image_file.filename):
                flash("Invalid image format.")
                return redirect(url_for("seller_dashboard"))

            extension = secure_filename(
                image_file.filename
            ).rsplit(".", 1)[1].lower()

            filename = f"{uuid.uuid4().hex}.{extension}"

            image_file.save(
                os.path.join(UPLOAD_FOLDER, filename)
            )

            image_path = f"uploads/products/{filename}"

        cursor.execute("""
            UPDATE products
            SET name = %s,
                description = %s,
                category = %s,
                price = %s,
                stock = %s,
                image = %s
            WHERE id = %s
        """, (
            name,
            description,
            category,
            price,
            stock,
            image_path,
            product_id
        ))

        connection.commit()
        flash("Product updated successfully!")

    except Exception:
        connection.rollback()
        app.logger.exception("Could not update product")
        flash("Unable to update product.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("seller_dashboard"))

# ---------------- PRODUCT AVAILABILITY ENABLE / DISABLE ----------------
@app.route("/seller-products/toggle/<int:product_id>", methods=["POST"])
@seller_required
def toggle_product(product_id):

    tab = request.form.get("tab", "flowers").strip().lower()
    if tab not in ("flowers", "candles", "bouquets"):
        tab = "flowers"

    raw_reason = request.form.get("reason", "")
    reason, error = validate_availability_reason(raw_reason)

    if error:
        flash(error)
        return redirect(url_for("seller_dashboard", tab=tab))

    target_status_raw = request.form.get("target_status", "").strip().lower()

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        connection.start_transaction()

        cursor.execute("""
            SELECT id, name, is_active
            FROM products
            WHERE id = %s
            FOR UPDATE
        """, (product_id,))

        product = cursor.fetchone()

        if not product:
            connection.rollback()
            flash("Product not found.")
            return redirect(url_for("seller_dashboard", tab=tab))

        previous_status = 1 if product["is_active"] else 0

        if target_status_raw in ("1", "enable", "enabled", "true"):
            new_status = 1
        elif target_status_raw in ("0", "disable", "disabled", "false"):
            new_status = 0
        else:
            new_status = 0 if previous_status == 1 else 1

        cursor.execute("""
            UPDATE products
            SET is_active = %s,
                availability_reason = %s,
                availability_updated_at = NOW(),
                availability_updated_by = %s
            WHERE id = %s
        """, (
            new_status,
            reason,
            session["user_id"],
            product_id
        ))

        cursor.execute("""
            INSERT INTO product_availability_history
            (product_id, previous_status, new_status, reason, seller_id)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            product_id,
            previous_status,
            new_status,
            reason,
            session["user_id"]
        ))

        connection.commit()

        action_word = "enabled" if new_status == 1 else "disabled"
        flash(f"'{product['name']}' has been {action_word} successfully.")

    except Exception:
        connection.rollback()
        app.logger.exception("Could not change product status")
        flash("Unable to update product status.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("seller_dashboard", tab=tab))


@app.route("/seller-products/availability-reason/<int:product_id>", methods=["POST"])
@seller_required
def update_availability_reason(product_id):

    tab = request.form.get("tab", "flowers").strip().lower()
    if tab not in ("flowers", "candles", "bouquets"):
        tab = "flowers"

    raw_reason = request.form.get("reason", "")
    reason, error = validate_availability_reason(raw_reason)

    if error:
        flash(error)
        return redirect(url_for("seller_dashboard", tab=tab))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        connection.start_transaction()

        cursor.execute("""
            SELECT id, name, is_active
            FROM products
            WHERE id = %s
            FOR UPDATE
        """, (product_id,))

        product = cursor.fetchone()

        if not product:
            connection.rollback()
            flash("Product not found.")
            return redirect(url_for("seller_dashboard", tab=tab))

        current_status = 1 if product["is_active"] else 0

        cursor.execute("""
            UPDATE products
            SET availability_reason = %s,
                availability_updated_at = NOW(),
                availability_updated_by = %s
            WHERE id = %s
        """, (
            reason,
            session["user_id"],
            product_id
        ))

        cursor.execute("""
            INSERT INTO product_availability_history
            (product_id, previous_status, new_status, reason, seller_id)
            VALUES (%s, %s, %s, %s, %s)
        """, (
            product_id,
            current_status,
            current_status,
            reason,
            session["user_id"]
        ))

        connection.commit()
        flash(f"Availability reason updated for '{product['name']}'.")

    except Exception:
        connection.rollback()
        app.logger.exception("Could not update availability reason")
        flash("Unable to update availability reason.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("seller_dashboard", tab=tab))

# ---------------- CART ----------------

@app.route("/cart")
def cart():
    return render_template("cart.html")

# ---------------- CHECKOUT ----------------

@app.route("/checkout")
def checkout():

    if "user_id" not in session:
        return redirect(url_for("login", next="/cart"))

    if session.get("role") != "customer":
        return redirect(url_for("home"))

    cart_items = session.get("cart", [])

    if not cart_items:
        flash("Your cart is empty. Please add products first.")
        return redirect(url_for("cart"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    verified_cart = []
    total = 0

    try:
        for item in cart_items:

            cursor.execute("""
                SELECT id, name, price, image, stock
                FROM products
                WHERE id = %s AND is_active = 1
            """, (item["product_id"],))

            product = cursor.fetchone()

            if not product:
                flash("A product in your cart is unavailable.")
                return redirect(url_for("cart"))

            quantity = int(item["quantity"])

            if quantity > product["stock"]:
                flash(
                    f"Only {product['stock']} units of "
                    f"{product['name']} are available."
                )
                return redirect(url_for("cart"))

            price = float(product["price"])
            subtotal = price * quantity

            verified_cart.append({
                "product_id": product["id"],
                "name": product["name"],
                "price": price,
                "image": (
                    url_for("static", filename=product["image"])
                    if product["image"] else ""
                ),
                "quantity": quantity,
                "subtotal": subtotal
            })

            total += subtotal

        session["cart"] = [
            {
                "product_id": item["product_id"],
                "name": item["name"],
                "price": item["price"],
                "image": item["image"],
                "quantity": item["quantity"]
            }
            for item in verified_cart
        ]

    finally:
        cursor.close()
        connection.close()

    upi_link = "upi://pay?" + urlencode({
        "pa": "maheshsudha794@oksbi",
        "pn": "Bloom and Glow",
        "am": f"{total:.2f}",
        "cu": "INR",
        "tn": "Bloom and Glow Order"
    })

    return render_template(
        "checkout.html",
        cart_items=verified_cart,
        total=total,
        upi_link=upi_link
    )

 
# ---------------- PLACE ORDER ----------------

@app.route("/place-order", methods=["POST"])
def place_order():

    if "user_id" not in session:
        return redirect(url_for("login", next="/cart"))

    if session.get("role") != "customer":
        flash("Only customers can place orders.")
        return redirect(url_for("home"))

    customer_name = request.form.get("customer_name", "").strip()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    city = request.form.get("city", "").strip()
    pincode = request.form.get("pincode", "").strip()
    payment_method = request.form.get("payment_method", "")

    latitude = request.form.get("latitude", "").strip()
    longitude = request.form.get("longitude", "").strip()

    if not all([
        customer_name, phone, address,
        city, pincode, payment_method
    ]):
        flash("Please complete all delivery details.")
        return redirect(url_for("checkout"))

    if payment_method not in ["COD", "UPI"]:
        flash("Invalid payment method.")
        return redirect(url_for("checkout"))

    cart_items = session.get("cart", [])

    if not cart_items:
        flash("Your cart is empty.")
        return redirect(url_for("cart"))

    try:
        latitude_value = float(latitude) if latitude else None
        longitude_value = float(longitude) if longitude else None

        if latitude_value is not None and not -90 <= latitude_value <= 90:
            raise ValueError()

        if longitude_value is not None and not -180 <= longitude_value <= 180:
            raise ValueError()

    except ValueError:
        flash("Invalid delivery location coordinates.")
        return redirect(url_for("checkout"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        connection.start_transaction()

        verified_items = []
        total = 0

        # Lock products while checking stock and calculating prices.
        for item in cart_items:

            product_id = int(item["product_id"])
            quantity = int(item["quantity"])

            if quantity < 1:
                raise ValueError("Invalid product quantity.")

            cursor.execute("""
                SELECT id, name, price, image, stock
                FROM products
                WHERE id = %s
                  AND is_active = 1
                FOR UPDATE
            """, (product_id,))

            product = cursor.fetchone()

            if not product:
                raise ValueError(
                    "A product in your cart is no longer available."
                )

            if quantity > product["stock"]:
                raise ValueError(
                    f"Only {product['stock']} units of "
                    f"{product['name']} are available."
                )

            price = float(product["price"])
            line_total = round(price * quantity, 2)

            verified_items.append({
                "product_id": product["id"],
                "name": product["name"],
                "image": product["image"],
                "price": price,
                "quantity": quantity,
                "line_total": line_total
            })

            total += line_total

        total = round(total, 2)

        payment_status = (
            "Pending Verification"
            if payment_method == "UPI"
            else "Cash on Delivery"
        )

        order_number = "BG" + uuid.uuid4().hex[:10].upper()

        cursor.execute("""
            INSERT INTO orders (
                order_number,
                customer_id,
                customer_name,
                phone,
                address,
                city,
                pincode,
                latitude,
                longitude,
                total_amount,
                payment_method,
                payment_status,
                order_status
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, 'Pending'
            )
        """, (
            order_number,
            session["user_id"],
            customer_name,
            phone,
            address,
            city,
            pincode,
            latitude_value,
            longitude_value,
            total,
            payment_method,
            payment_status
        ))

        order_id = cursor.lastrowid

        for item in verified_items:

            cursor.execute("""
                INSERT INTO order_items (
                    order_id,
                    product_name,
                    product_image,
                    unit_price,
                    quantity,
                    line_total
                )
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                order_id,
                item["name"],
                item["image"],
                item["price"],
                item["quantity"],
                item["line_total"]
            ))

            cursor.execute("""
                UPDATE products
                SET stock = stock - %s
                WHERE id = %s AND stock >= %s
            """, (
                item["quantity"],
                item["product_id"],
                item["quantity"]
            ))

            if cursor.rowcount != 1:
                raise ValueError(
                    f"Stock update failed for {item['name']}."
                )

        connection.commit()

        session.pop("cart", None)

        return render_template(
            "order_success.html",
            customer_name=customer_name,
            payment_method=payment_method,
            payment_status=payment_status,
            order_number=order_number
        )

    except ValueError as error:
        connection.rollback()
        flash(str(error))
        return redirect(url_for("cart"))

    except Exception:
        connection.rollback()
        app.logger.exception("Order placement failed")
        flash("Unable to place your order. Please try again.")
        return redirect(url_for("checkout"))

    finally:
        cursor.close()
        connection.close() 

# ---------------- VIDEOS ----------------

@app.route("/videos")
def videos():
    return render_template("videos.html")


# ---------------- REVIEWS ----------------

@app.route("/reviews")
def reviews():
    return render_template("reviews.html")


# ---------------- ABOUT ----------------

@app.route("/about")
def about():
    return render_template("about.html")


# ---------------- CONTACT ----------------

@app.route("/contact")
def contact():
    prefill_order_id = request.args.get("order_id", "").strip()
    return render_template("contact.html", prefill_order_id=prefill_order_id)


def _seller_orders_redirect():
    category = request.form.get("category", "").strip()
    view = request.form.get("view", "pending").strip().lower()
    if category not in MAIN_CATEGORIES + ["Other"]:
        category = ""
    if view not in ("pending", "completed"):
        view = "pending"
    params = {}
    if category:
        params["category"] = category
    if view:
        params["view"] = view
    return redirect(url_for("seller_orders", **params))


# ---------------- SELLER ORDER MANAGEMENT ----------------

@app.route("/seller/orders")
@seller_required
def seller_orders():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Load products lookup so order items map accurately to categories
        cursor.execute("""
            SELECT name, image, category
            FROM products
        """)
        db_name_map = {}
        db_image_map = {}
        for prod in cursor.fetchall():
            cat = (prod.get("category") or "").strip()
            if cat not in MAIN_CATEGORIES:
                continue
            pname = (prod.get("name") or "").strip().lower()
            pimg = (prod.get("image") or "").strip().lower()
            if pname:
                db_name_map[pname] = cat
            if pimg:
                db_image_map[pimg] = cat

        # Load all orders (never drop or alter existing orders)
        cursor.execute("""
            SELECT
                o.*,
                (
                    SELECT ot.status
                    FROM order_tracking ot
                    WHERE ot.order_id = o.id
                    ORDER BY ot.id DESC
                    LIMIT 1
                ) AS latest_stage
            FROM orders o
            ORDER BY o.id DESC
        """)
        all_orders = cursor.fetchall()

        # Load all order items
        cursor.execute("""
            SELECT *
            FROM order_items
            ORDER BY id ASC
        """)
        items_by_order = {}
        for item in cursor.fetchall():
            item["category"] = resolve_item_category(
                item.get("product_name"),
                item.get("product_image"),
                db_name_map,
                db_image_map
            )
            items_by_order.setdefault(item["order_id"], []).append(item)

        # Load all tracking updates (chronological order)
        cursor.execute("""
            SELECT *
            FROM order_tracking
            ORDER BY id ASC
        """)
        tracking_by_order = {}
        for update in cursor.fetchall():
            tracking_by_order.setdefault(update["order_id"], []).append(update)

        # Load all customization requests and group by normalized order_number
        cursor.execute("""
            SELECT *
            FROM customization_requests
            ORDER BY id ASC
        """)
        customizations_by_order_number = {}
        all_order_numbers = {
            (o.get("order_number") or "").strip().upper()
            for o in all_orders
        }
        orphan_customizations = []

        for req_row in cursor.fetchall():
            key = (req_row.get("order_id") or "").strip().upper()
            customizations_by_order_number.setdefault(key, []).append(req_row)
            if key not in all_order_numbers:
                orphan_customizations.append(req_row)

        pending_orders = []
        completed_orders = []

        pending_by_category = {cat: [] for cat in MAIN_CATEGORIES}
        completed_by_category = {cat: [] for cat in MAIN_CATEGORIES}
        pending_other = []
        completed_other = []

        for order in all_orders:
            order_items = items_by_order.get(order["id"], [])
            order_updates = tracking_by_order.get(order["id"], [])
            order_key = (order.get("order_number") or "").strip().upper()
            order_customizations = customizations_by_order_number.get(order_key, [])

            # Preserve distinct category order (Flowers, Candles, Bouquets, Other)
            present_cats = []
            seen = set()
            for item in order_items:
                c = item["category"]
                if c not in seen:
                    seen.add(c)
                    present_cats.append(c)

            if not present_cats:
                present_cats = ["Other"]

            ordered_cats = [c for c in MAIN_CATEGORIES if c in seen]
            if "Other" in seen or not ordered_cats:
                ordered_cats.append("Other")

            order["items"] = order_items
            order["categories"] = ordered_cats
            order["tracking_updates"] = order_updates
            order["customizations"] = order_customizations

            # Pull latest photo and dispatch info for quick glance
            latest_photo = None
            latest_courier = None
            latest_tracking_no = None
            for upd in reversed(order_updates):
                if not latest_photo and upd.get("photo_path"):
                    latest_photo = upd["photo_path"]
                if not latest_courier and upd.get("courier_name"):
                    latest_courier = upd["courier_name"]
                if not latest_tracking_no and upd.get("tracking_number"):
                    latest_tracking_no = upd["tracking_number"]

            order["latest_photo"] = latest_photo
            order["latest_courier"] = latest_courier
            order["latest_tracking_number"] = latest_tracking_no

            if order["order_status"] == "Completed":
                completed_orders.append(order)
                for cat in ordered_cats:
                    if cat in completed_by_category:
                        completed_by_category[cat].append(order)
                    else:
                        completed_other.append(order)
            else:
                pending_orders.append(order)
                for cat in ordered_cats:
                    if cat in pending_by_category:
                        pending_by_category[cat].append(order)
                    else:
                        pending_other.append(order)

        if pending_other:
            pending_by_category["Other"] = pending_other
        if completed_other:
            completed_by_category["Other"] = completed_other

        has_other = bool(pending_other or completed_other)
        category_tabs = MAIN_CATEGORIES + (["Other"] if has_other else [])

        category_counts = {
            cat: {
                "pending": len(pending_by_category.get(cat, [])),
                "completed": len(completed_by_category.get(cat, [])),
                "total": len(pending_by_category.get(cat, [])) + len(completed_by_category.get(cat, []))
            }
            for cat in category_tabs
        }

    finally:
        cursor.close()
        connection.close()

    active_view = request.args.get("view", "pending").strip().lower()
    if active_view not in ("pending", "completed"):
        active_view = "pending"

    active_category = request.args.get("category", "Flowers").strip()
    if active_category not in category_tabs:
        active_category = "Flowers"

    return render_template(
        "seller_orders.html",
        pending_orders=pending_orders,
        completed_orders=completed_orders,
        pending_by_category=pending_by_category,
        completed_by_category=completed_by_category,
        category_tabs=category_tabs,
        category_counts=category_counts,
        order_stages=ORDER_STAGES,
        orphan_customizations=orphan_customizations,
        active_view=active_view,
        active_category=active_category
    )


# ---------------- UPDATE ORDER STAGE ----------------

@app.route(
    "/seller/orders/update/<int:order_id>",
    methods=["POST"]
)
@seller_required
def update_order_stage(order_id):

    status = request.form.get("status", "").strip()
    note = request.form.get("note", "").strip()

    if status not in ORDER_STAGES:
        flash("Invalid order status.")
        return _seller_orders_redirect()

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id, order_number FROM orders WHERE id = %s",
            (order_id,)
        )

        order = cursor.fetchone()

        if not order:
            flash("Order not found.")
            return _seller_orders_redirect()

        cursor.execute("""
            INSERT INTO order_tracking
            (order_id, status, note)
            VALUES (%s, %s, %s)
        """, (order_id, status, note or f"Order moved to {status}."))

        cursor.execute("""
            UPDATE orders
            SET order_status = %s
            WHERE id = %s
        """, (status, order_id))

        connection.commit()

        flash(f"Order {order['order_number']} updated to '{status}'.")

    except Exception:
        connection.rollback()
        app.logger.exception("Order stage update failed")
        flash("Unable to update order progress.")

    finally:
        cursor.close()
        connection.close()

    return _seller_orders_redirect()


# ---------------- UPLOAD FINISHED PRODUCT PHOTO ----------------

@app.route(
    "/seller/orders/photo/<int:order_id>",
    methods=["POST"]
)
@seller_required
def upload_order_photo(order_id):

    image_file = request.files.get("photo")
    note = request.form.get("note", "").strip() or "Finished product photo uploaded."

    if not image_file or not image_file.filename:
        flash("Please select a product photo.")
        return _seller_orders_redirect()

    if not allowed_order_image(image_file.filename):
        flash("Only PNG, JPG, JPEG and WEBP images are allowed.")
        return _seller_orders_redirect()

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id, order_number FROM orders WHERE id = %s",
            (order_id,)
        )

        order = cursor.fetchone()

        if not order:
            flash("Order not found.")
            return _seller_orders_redirect()

        extension = secure_filename(
            image_file.filename
        ).rsplit(".", 1)[1].lower()

        filename = f"{uuid.uuid4().hex}.{extension}"

        image_file.save(
            os.path.join(ORDER_UPLOAD_FOLDER, filename)
        )

        photo_path = f"uploads/orders/{filename}"

        cursor.execute("""
            INSERT INTO order_tracking
            (order_id, status, note, photo_path)
            VALUES (%s, 'Photo Sent', %s, %s)
        """, (
            order_id,
            note,
            photo_path
        ))

        cursor.execute("""
            UPDATE orders
            SET order_status = 'Photo Sent'
            WHERE id = %s
        """, (order_id,))

        connection.commit()

        flash(f"Finished product photo shared for order {order['order_number']}!")

    except Exception:
        connection.rollback()
        app.logger.exception("Order photo upload failed")
        flash("Unable to upload product photo.")

    finally:
        cursor.close()
        connection.close()

    return _seller_orders_redirect()


# ---------------- DISPATCH INFORMATION ----------------

@app.route(
    "/seller/orders/dispatch/<int:order_id>",
    methods=["POST"]
)
@seller_required
def update_dispatch(order_id):

    courier_name = request.form.get(
        "courier_name", ""
    ).strip()

    tracking_number = request.form.get(
        "tracking_number", ""
    ).strip()

    note = request.form.get("note", "").strip() or "Order dispatched."

    if not courier_name and not tracking_number:
        flash("Enter courier name or tracking number.")
        return _seller_orders_redirect()

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id, order_number FROM orders WHERE id = %s",
            (order_id,)
        )

        order = cursor.fetchone()
        if not order:
            flash("Order not found.")
            return _seller_orders_redirect()

        cursor.execute("""
            INSERT INTO order_tracking
            (
                order_id,
                status,
                note,
                courier_name,
                tracking_number
            )
            VALUES (%s, 'Sent', %s, %s, %s)
        """, (
            order_id,
            note,
            courier_name,
            tracking_number
        ))

        cursor.execute("""
            UPDATE orders
            SET order_status = 'Sent'
            WHERE id = %s
        """, (order_id,))

        connection.commit()

        flash(f"Dispatch details saved for order {order['order_number']}!")

    except Exception:
        connection.rollback()
        app.logger.exception("Dispatch update failed")
        flash("Unable to save dispatch information.")

    finally:
        cursor.close()
        connection.close()

    return _seller_orders_redirect()

# ---------------- CUSTOMER ORDER TRACKING ----------------

@app.route("/my-orders")
def my_orders():

    if session.get("role") != "customer":
        flash("Please sign in to view your orders.")
        return redirect(url_for("login"))

    connection = get_db_connection()

    try:
        # Fetch all customer orders
        order_cursor = connection.cursor(dictionary=True, buffered=True)

        order_cursor.execute("""
            SELECT *
            FROM orders
            WHERE customer_id = %s
            ORDER BY id DESC
        """, (session["user_id"],))

        orders = order_cursor.fetchall()
        order_cursor.close()

        # Fetch items and tracking updates for each order
        for order in orders:

            item_cursor = connection.cursor(
                dictionary=True,
                buffered=True
            )

            item_cursor.execute("""
                SELECT *
                FROM order_items
                WHERE order_id = %s
                ORDER BY id
            """, (order["id"],))

            order["items"] = item_cursor.fetchall()
            item_cursor.close()

            # Count total quantities
            order["item_count"] = sum(
                int(item["quantity"])
                for item in order["items"]
            )

            tracking_cursor = connection.cursor(
                dictionary=True,
                buffered=True
            )

            tracking_cursor.execute("""
                SELECT *
                FROM order_tracking
                WHERE order_id = %s
                ORDER BY id ASC
            """, (order["id"],))

            order["updates"] = tracking_cursor.fetchall()
            tracking_cursor.close()

            # Fetch customization requests linked to this order number
            custom_cursor = connection.cursor(
                dictionary=True,
                buffered=True
            )
            custom_cursor.execute("""
                SELECT *
                FROM customization_requests
                WHERE UPPER(TRIM(order_id)) = UPPER(TRIM(%s))
                ORDER BY id ASC
            """, (order["order_number"],))
            order["customizations"] = custom_cursor.fetchall()
            custom_cursor.close()

            # Check cancellation period
            time_cursor = connection.cursor(
                dictionary=True,
                buffered=True
            )

            time_cursor.execute("""
                SELECT
                    TIMESTAMPDIFF(
                        SECOND,
                        created_at,
                        NOW()
                    ) AS seconds_passed
                FROM orders
                WHERE id = %s AND customer_id = %s
            """, (order["id"], session["user_id"]))

            time_result = time_cursor.fetchone()
            time_cursor.close()

            seconds_passed = (
                time_result["seconds_passed"]
                if time_result else None
            )

            order["can_cancel"] = (
                seconds_passed is not None
                and 0 <= seconds_passed <= 86400
                and order["order_status"] not in (
                    "Cancelled",
                    "Completed",
                    "Sent"
                )
            )

    finally:
        connection.close()

    return render_template(
        "my_orders.html",
        orders=orders,
        order_stages=ORDER_STAGES
    )

#-----------------cancellation route----------------
@app.route("/cancel-order/<int:order_id>", methods=["POST"])
def cancel_order(order_id):

    if session.get("role") != "customer":
        flash("Please sign in to cancel an order.")
        return redirect(url_for("login"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        connection.start_transaction()

        cursor.execute("""
            SELECT id, order_number, order_status,
                   TIMESTAMPDIFF(SECOND, created_at, NOW()) AS seconds_passed
            FROM orders
            WHERE id = %s AND customer_id = %s
            FOR UPDATE
        """, (order_id, session["user_id"]))

        order = cursor.fetchone()

        if not order:
            connection.rollback()
            flash("Order not found.")
            return redirect(url_for("my_orders"))

        if order["order_status"] in ("Cancelled", "Completed", "Sent"):
            connection.rollback()
            flash("This order can no longer be cancelled.")
            return redirect(url_for("my_orders"))

        if order["seconds_passed"] is None or not (
            0 <= order["seconds_passed"] <= 86400
        ):
            connection.rollback()
            flash("The 24-hour cancellation period has expired.")
            return redirect(url_for("my_orders"))

        cursor.execute("""
            UPDATE orders
            SET order_status = 'Cancelled'
            WHERE id = %s AND customer_id = %s
        """, (order_id, session["user_id"]))

        cursor.execute("""
            INSERT INTO order_tracking (order_id, status, note)
            VALUES (%s, %s, %s)
        """, (
            order_id,
            "Cancelled",
            "The customer cancelled this order."
        ))

        connection.commit()
        flash("Your order has been cancelled.")

    except Exception:
        connection.rollback()
        app.logger.exception("Order cancellation failed")
        flash("Unable to cancel your order. Please try again.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("my_orders"))

# ---------------- CUSTOMER CUSTOMIZATION REQUEST ----------------

@app.route("/customization-request", methods=["POST"])
def customization_request():

    if session.get("role") != "customer":
        flash("Please sign in with your customer account.")
        return redirect(url_for("login"))

    order_number = request.form.get("order_id", "").strip()
    product = request.form.get("product", "").strip()
    colours = request.form.get("colours", "").strip()
    details = request.form.get("details", "").strip()

    if not order_number or not product or not colours:
        flash("Please fill in all required fields.")
        return redirect(url_for("contact", order_id=order_number))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Confirm this order belongs to the logged-in customer.
        cursor.execute("""
            SELECT id, order_number
            FROM orders
            WHERE UPPER(TRIM(order_number)) = UPPER(TRIM(%s))
              AND customer_id = %s
        """, (
            order_number,
            session["user_id"]
        ))

        order = cursor.fetchone()

        if not order:
            flash("Order not found in your account.")
            return redirect(url_for("contact", order_id=order_number))

        cursor.execute("""
            INSERT INTO customization_requests
            (order_id, product, colours, details)
            VALUES (%s, %s, %s, %s)
        """, (
            order["order_number"],
            product,
            colours,
            details
        ))

        connection.commit()

        flash("Your customization request has been submitted and linked to your order!")

    except Exception:
        connection.rollback()
        app.logger.exception("Customization request failed")
        flash("Unable to submit your customization request.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("contact"))


# ---------------- FORGOT PASSWORD & RESET PASSWORD (LINK + OTP) ----------------

PASSWORD_RESET_EXPIRY_MINUTES = 15
PASSWORD_RESET_MAX_OTP_ATTEMPTS = 5
PASSWORD_RESET_EMAIL_RATE_LIMIT = 3
PASSWORD_RESET_IP_RATE_LIMIT = 5


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        if not email or "@" not in email:
            flash("Please enter a valid email address.")
            return render_template("forgot_password.html", email=email)

        client_ip = get_client_ip()
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        generic_message = (
            "If an account with that email address exists, we have sent a "
            "password reset link and a 6-digit OTP. Both expire in 15 minutes."
        )

        try:
            # Rate limit by IP address (15-minute window)
            if client_ip:
                cursor.execute("""
                    SELECT COUNT(*) AS cnt
                    FROM password_reset_requests
                    WHERE request_ip = %s
                      AND created_at >= DATE_SUB(NOW(), INTERVAL 15 MINUTE)
                """, (client_ip,))
                ip_count = cursor.fetchone()["cnt"]
                if ip_count >= PASSWORD_RESET_IP_RATE_LIMIT:
                    flash("Too many password reset requests. Please wait 15 minutes and try again.")
                    return render_template("forgot_password.html", email=email), 429

            # Rate limit by email address (15-minute window)
            cursor.execute("""
                SELECT COUNT(*) AS cnt
                FROM password_reset_requests
                WHERE email = %s
                  AND created_at >= DATE_SUB(NOW(), INTERVAL 15 MINUTE)
            """, (email,))
            email_count = cursor.fetchone()["cnt"]
            if email_count >= PASSWORD_RESET_EMAIL_RATE_LIMIT:
                flash("Too many reset requests for this email. Please wait 15 minutes before trying again.")
                return render_template("forgot_password.html", email=email), 429

            cursor.execute("""
                SELECT id, name, email, role
                FROM users
                WHERE email = %s
            """, (email,))
            user = cursor.fetchone()

            if user:
                raw_token = secrets.token_urlsafe(32)
                token_hash = hash_reset_token(raw_token)
                otp = f"{secrets.randbelow(1000000):06d}"
                otp_hash = generate_password_hash(otp)

                # Invalidate any older unused reset tokens for this account
                cursor.execute("""
                    UPDATE password_reset_requests
                    SET is_used = 1,
                        used_at = NOW()
                    WHERE user_id = %s
                      AND is_used = 0
                """, (user["id"],))

                cursor.execute("""
                    INSERT INTO password_reset_requests (
                        user_id,
                        email,
                        token_hash,
                        otp_hash,
                        attempts,
                        max_attempts,
                        is_used,
                        expires_at,
                        request_ip
                    )
                    VALUES (
                        %s, %s, %s, %s, 0, %s, 0,
                        DATE_ADD(NOW(), INTERVAL %s MINUTE), %s
                    )
                """, (
                    user["id"],
                    user["email"],
                    token_hash,
                    otp_hash,
                    PASSWORD_RESET_MAX_OTP_ATTEMPTS,
                    PASSWORD_RESET_EXPIRY_MINUTES,
                    client_ip or None
                ))

                connection.commit()

                base_url = os.getenv("APP_BASE_URL", "").strip().rstrip("/")
                if not base_url:
                    base_url = request.url_root.rstrip("/")
                reset_url = f"{base_url}{url_for('reset_password', token=raw_token)}"

                sent = send_password_reset_email(
                    user["email"],
                    user["name"],
                    otp,
                    reset_url
                )
                if not sent:
                    app.logger.warning(
                        "Password reset email could not be delivered for user_id=%s",
                        user["id"]
                    )
                    flash(
                        "We could not send the reset email right now because email service "
                        "is not configured or temporarily unavailable. Please try again later."
                    )
                    return render_template("forgot_password.html", email=email)

            flash(generic_message)
            return render_template("forgot_password.html", email="", submitted=True)

        except Exception:
            connection.rollback()
            app.logger.exception("Forgot password request failed")
            flash("Unable to process your request right now. Please try again.")
            return render_template("forgot_password.html", email=email)

        finally:
            cursor.close()
            connection.close()

    return render_template("forgot_password.html", email="")


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):

    if not token or len(token) < 20:
        flash("This password reset link is invalid.")
        return redirect(url_for("forgot_password"))

    token_hash = hash_reset_token(token)
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        if request.method == "GET":
            cursor.execute("""
                SELECT
                    id,
                    email,
                    attempts,
                    max_attempts,
                    is_used,
                    expires_at <= NOW() AS is_expired
                FROM password_reset_requests
                WHERE token_hash = %s
            """, (token_hash,))
            reset_row = cursor.fetchone()

            if not reset_row:
                return render_template(
                    "reset_password.html",
                    token_invalid=True,
                    error_message="This password reset link is invalid."
                ), 400

            if reset_row["is_used"]:
                return render_template(
                    "reset_password.html",
                    token_invalid=True,
                    error_message="This password reset link has already been used."
                ), 400

            if reset_row["is_expired"]:
                return render_template(
                    "reset_password.html",
                    token_invalid=True,
                    error_message="This password reset link has expired. Please request a new one."
                ), 400

            if reset_row["attempts"] >= reset_row["max_attempts"]:
                return render_template(
                    "reset_password.html",
                    token_invalid=True,
                    error_message="Maximum incorrect OTP attempts reached. Please request a new reset link."
                ), 400

            remaining = reset_row["max_attempts"] - reset_row["attempts"]
            return render_template(
                "reset_password.html",
                token=token,
                email=reset_row["email"],
                remaining_attempts=remaining,
                token_invalid=False
            )

        # POST: verify token, OTP, and new password
        otp = request.form.get("otp", "").strip()
        new_password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        connection.start_transaction()

        cursor.execute("""
            SELECT
                id,
                user_id,
                email,
                otp_hash,
                attempts,
                max_attempts,
                is_used,
                expires_at <= NOW() AS is_expired
            FROM password_reset_requests
            WHERE token_hash = %s
            FOR UPDATE
        """, (token_hash,))
        reset_row = cursor.fetchone()

        if not reset_row:
            connection.rollback()
            return render_template(
                "reset_password.html",
                token_invalid=True,
                error_message="This password reset link is invalid."
            ), 400

        if reset_row["is_used"]:
            connection.rollback()
            return render_template(
                "reset_password.html",
                token_invalid=True,
                error_message="This password reset link has already been used."
            ), 400

        if reset_row["is_expired"]:
            connection.rollback()
            return render_template(
                "reset_password.html",
                token_invalid=True,
                error_message="This password reset link has expired. Please request a new one."
            ), 400

        if reset_row["attempts"] >= reset_row["max_attempts"]:
            connection.rollback()
            return render_template(
                "reset_password.html",
                token_invalid=True,
                error_message="Maximum incorrect OTP attempts reached. Please request a new reset link."
            ), 400

        remaining = reset_row["max_attempts"] - reset_row["attempts"]

        # Validate password fields BEFORE counting OTP attempts only if format missing?
        # Check OTP first so attackers cannot probe OTP with dummy passwords without increment.
        if not re.fullmatch(r"\d{6}", otp) or not check_password_hash(reset_row["otp_hash"], otp):
            new_attempts = reset_row["attempts"] + 1
            cursor.execute("""
                UPDATE password_reset_requests
                SET attempts = %s
                WHERE id = %s
            """, (new_attempts, reset_row["id"]))

            if new_attempts >= reset_row["max_attempts"]:
                cursor.execute("""
                    UPDATE password_reset_requests
                    SET is_used = 1,
                        used_at = NOW()
                    WHERE id = %s
                """, (reset_row["id"],))
                connection.commit()
                return render_template(
                    "reset_password.html",
                    token_invalid=True,
                    error_message="Maximum incorrect OTP attempts (5) reached. Please request a new reset link."
                ), 400

            connection.commit()
            left = reset_row["max_attempts"] - new_attempts
            flash(f"Invalid OTP. You have {left} attempt(s) remaining.")
            return render_template(
                "reset_password.html",
                token=token,
                email=reset_row["email"],
                remaining_attempts=left,
                token_invalid=False
            ), 400

        if len(new_password) < 8:
            connection.rollback()
            flash("New password must contain at least 8 characters.")
            return render_template(
                "reset_password.html",
                token=token,
                email=reset_row["email"],
                remaining_attempts=remaining,
                token_invalid=False
            ), 400

        if new_password != confirm_password:
            connection.rollback()
            flash("Passwords do not match. Please confirm your new password.")
            return render_template(
                "reset_password.html",
                token=token,
                email=reset_row["email"],
                remaining_attempts=remaining,
                token_invalid=False
            ), 400

        new_password_hash = generate_password_hash(new_password)

        cursor.execute("""
            UPDATE users
            SET password_hash = %s
            WHERE id = %s
        """, (new_password_hash, reset_row["user_id"]))

        cursor.execute("""
            UPDATE password_reset_requests
            SET is_used = 1,
                used_at = NOW()
            WHERE id = %s
        """, (reset_row["id"],))

        connection.commit()

        flash("Your password has been reset successfully! Please sign in with your new password.")
        return redirect(url_for("login"))

    except Exception:
        connection.rollback()
        app.logger.exception("Password reset failed")
        flash("Unable to reset your password right now. Please try again.")
        return render_template(
            "reset_password.html",
            token=token,
            token_invalid=False
        ), 500

    finally:
        cursor.close()
        connection.close()


# ---------------- RUN APPLICATION ----------------
if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=os.getenv("FLASK_DEBUG", "0") == "1"
    )
