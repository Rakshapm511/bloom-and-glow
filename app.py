import os
import json
import mysql.connector
import hashlib
import secrets
import smtplib

from email.message import EmailMessage
from functools import wraps
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from flask import jsonify
from flask import (
    Flask,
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
import uuid
# ---------------- FLASK CONFIGURATION ----------------
app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")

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


# ---------------- PASSWORD RESET CONFIGURATION ----------------

RESET_EXPIRY_MINUTES = 15
MAX_OTP_ATTEMPTS = 5
MAX_RESET_EMAILS_PER_HOUR = 3


def hash_reset_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_reset_csrf_token():
    if "password_reset_csrf" not in session:
        session["password_reset_csrf"] = secrets.token_urlsafe(32)

    return session["password_reset_csrf"]


def valid_reset_csrf_token():
    expected = session.get("password_reset_csrf", "")
    submitted = request.form.get("csrf_token", "")

    return (
        bool(expected)
        and bool(submitted)
        and secrets.compare_digest(expected, submitted)
    )


def send_password_reset_email(recipient, reset_url, otp):

    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = os.getenv("SMTP_USERNAME")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM", smtp_username)

    if not all([
        smtp_host,
        smtp_username,
        smtp_password,
        smtp_from
    ]):
        raise RuntimeError("Email configuration is incomplete.")

    message = EmailMessage()

    message["Subject"] = "Bloom & Glow - Password Reset"
    message["From"] = smtp_from
    message["To"] = recipient

    message.set_content(f"""Hello,

We received a request to reset your Bloom & Glow password.

You can reset it in either of two ways:

OPTION 1: Click this link to go straight to the reset page:
{reset_url}

OPTION 2: Enter this 6-digit OTP on the Bloom & Glow website
(on the page that opened after you entered your email):

{otp}

This expires in {RESET_EXPIRY_MINUTES} minutes.

If you did not request this, you can safely ignore this email.

Bloom & Glow Team
""")

    with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
        server.starttls()
        server.login(smtp_username, smtp_password)
        server.send_message(message)

# ---------------- SELLER AUTHENTICATION ----------------
def seller_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("user_id"):
            flash("Please sign in with your seller account.")
            return redirect(url_for("login"))

        if session.get("role") != "seller":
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


# ---------------- FORGOT PASSWORD ----------------

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():

    if request.method == "GET":
        return render_template(
            "forgot_password.html",
            csrf_token=get_reset_csrf_token()
        )

    if not valid_reset_csrf_token():
        flash("Invalid request. Please try again.")
        return redirect(url_for("forgot_password"))

    email = request.form.get("email", "").strip().lower()

    if not email or len(email) > 254:
        flash("If an account exists for that email, a reset email will be sent.")
        return redirect(url_for("forgot_password"))

    connection = None
    cursor = None
    request_id = 0

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

        cursor.execute("""
            SELECT id, email
            FROM users
            WHERE email = %s
        """, (email,))

        user = cursor.fetchone()

        if user:

            # Limit reset emails to 3 per account per hour.
            cursor.execute("""
                SELECT COUNT(*) AS request_count
                FROM password_reset_requests
                WHERE user_id = %s
                  AND created_at >=
                      UTC_TIMESTAMP() - INTERVAL 1 HOUR
            """, (user["id"],))

            count_result = cursor.fetchone()

            if count_result["request_count"] < MAX_RESET_EMAILS_PER_HOUR:

                # Invalidate previous unused reset requests.
                cursor.execute("""
                    UPDATE password_reset_requests
                    SET used_at = UTC_TIMESTAMP()
                    WHERE user_id = %s
                      AND used_at IS NULL
                """, (user["id"],))

                # Generate a random reset link token and 6-digit OTP.
                token = secrets.token_urlsafe(32)
                otp = f"{secrets.randbelow(1000000):06d}"

                token_hash = hash_reset_token(token)
                otp_hash = generate_password_hash(otp)

                cursor.execute("""
                    INSERT INTO password_reset_requests
                    (
                        user_id,
                        token_hash,
                        otp_hash,
                        attempts,
                        created_at,
                        expires_at
                    )
                    VALUES (
                        %s,
                        %s,
                        %s,
                        0,
                        UTC_TIMESTAMP(),
                        DATE_ADD(UTC_TIMESTAMP(), INTERVAL 15 MINUTE)
                    )
                """, (
                    user["id"],
                    token_hash,
                    otp_hash
                ))
                request_id = cursor.lastrowid
                connection.commit()

                base_url = os.getenv(
                    "APP_BASE_URL",
                    request.url_root.rstrip("/")
                ).rstrip("/")

                reset_url = (
                    base_url
                    + url_for("reset_password", token=token)
                )

                try:
                    send_password_reset_email(
                        user["email"],
                        reset_url,
                        otp
                    )

                except Exception:
                    app.logger.exception(
                        "Password reset email could not be sent."
                    )

                    # Invalidate the token if email delivery fails.
                    cursor.execute("""
                        UPDATE password_reset_requests
                        SET used_at = UTC_TIMESTAMP()
                        WHERE token_hash = %s
                    """, (token_hash,))

                    connection.commit()

    except Exception:
        if connection:
            connection.rollback()

        app.logger.exception("Forgot password request failed.")

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    # Same response whether the account exists or not.
    session["reset_request_id"] = request_id
    session.pop("otp_verified_request_id", None)
    flash(
        "If an account exists for that email, we've sent a 6-digit OTP "
        "and a reset link. Enter the OTP below, or click the link in your email."
    )
    return redirect(url_for("verify_otp"))

# ---------------- RESET PASSWORD HELPERS ----------------

def validate_new_password(password, confirm_password):
    if len(password) < 8:
        return "Password must contain at least 8 characters."
    if password != confirm_password:
        return "Passwords do not match."
    return None


def finish_password_reset(cursor, user_id, password):
    cursor.execute("""
        UPDATE users SET password_hash = %s WHERE id = %s
    """, (generate_password_hash(password), user_id))

    # Invalidate every outstanding reset request for this account.
    cursor.execute("""
        UPDATE password_reset_requests
        SET used_at = UTC_TIMESTAMP()
        WHERE user_id = %s AND used_at IS NULL
    """, (user_id,))


# ---------------- OPTION 1: RESET VIA EMAIL LINK (no OTP needed) ----------------

@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

        query = """
            SELECT id, user_id
            FROM password_reset_requests
            WHERE token_hash = %s
              AND expires_at > UTC_TIMESTAMP()
              AND used_at IS NULL
        """
        cursor.execute(query, (hash_reset_token(token),))
        record = cursor.fetchone()

        if not record:
            flash("This reset link is invalid or has expired.")
            return redirect(url_for("forgot_password"))

        if request.method == "GET":
            return render_template(
                "reset_password.html",
                csrf_token=get_reset_csrf_token()
            )

        # ---- POST ----
        if not valid_reset_csrf_token():
            flash("Invalid request. Please try again.")
            return redirect(request.url)

        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        error = validate_new_password(password, confirm_password)
        if error:
            flash(error)
            return render_template(
                "reset_password.html",
                csrf_token=get_reset_csrf_token()
            )

        finish_password_reset(cursor, record["user_id"], password)
        connection.commit()

        session.clear()
        flash("Password changed successfully! Please sign in.")
        return redirect(url_for("login"))

    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Password reset via link failed.")
        flash("Unable to reset your password. Please try again.")
        return redirect(url_for("forgot_password"))

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# ---------------- OPTION 2: VERIFY OTP ON THE WEBSITE ----------------

@app.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():

    request_id = session.get("reset_request_id")

    if request_id is None:
        flash("Please enter your email first.")
        return redirect(url_for("forgot_password"))

    if request.method == "GET":
        return render_template(
            "verify_otp.html",
            csrf_token=get_reset_csrf_token()
        )

    if not valid_reset_csrf_token():
        flash("Invalid request. Please try again.")
        return redirect(url_for("verify_otp"))

    otp = request.form.get("otp", "").strip()

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)
        connection.start_transaction()

        cursor.execute("""
            SELECT id, user_id, otp_hash, attempts
            FROM password_reset_requests
            WHERE id = %s
              AND expires_at > UTC_TIMESTAMP()
              AND used_at IS NULL
            FOR UPDATE
        """, (request_id,))

        record = cursor.fetchone()

        if not record:
            connection.rollback()
            flash("Invalid or expired OTP. Please request a new one.")
            return redirect(url_for("forgot_password"))

        if record["attempts"] >= MAX_OTP_ATTEMPTS:
            cursor.execute("""
                UPDATE password_reset_requests
                SET used_at = UTC_TIMESTAMP() WHERE id = %s
            """, (record["id"],))
            connection.commit()
            flash("Too many incorrect attempts. Request a new OTP.")
            return redirect(url_for("forgot_password"))

        otp_is_valid = (
            len(otp) == 6
            and otp.isdigit()
            and check_password_hash(record["otp_hash"], otp)
        )

        if not otp_is_valid:
            cursor.execute("""
                UPDATE password_reset_requests
                SET attempts = attempts + 1,
                    used_at = CASE
                        WHEN attempts + 1 >= %s THEN UTC_TIMESTAMP()
                        ELSE used_at
                    END
                WHERE id = %s
            """, (MAX_OTP_ATTEMPTS, record["id"]))
            connection.commit()

            if record["attempts"] + 1 >= MAX_OTP_ATTEMPTS:
                flash("Too many incorrect attempts. Request a new OTP.")
                return redirect(url_for("forgot_password"))

            flash("Incorrect OTP. Please try again.")
            return redirect(url_for("verify_otp"))

        # OTP correct
        connection.commit()
        session["otp_verified_request_id"] = record["id"]
        return redirect(url_for("set_new_password"))

    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("OTP verification failed.")
        flash("Unable to verify OTP. Please try again.")
        return redirect(url_for("verify_otp"))

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


# ---------------- NEW PASSWORD PAGE AFTER OTP IS VERIFIED ----------------

@app.route("/set-new-password", methods=["GET", "POST"])
def set_new_password():

    verified_id = session.get("otp_verified_request_id")

    if not verified_id:
        flash("Please verify your OTP first.")
        return redirect(url_for("verify_otp"))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True, buffered=True)

        cursor.execute("""
            SELECT id, user_id
            FROM password_reset_requests
            WHERE id = %s
              AND expires_at > UTC_TIMESTAMP()
              AND used_at IS NULL
        """, (verified_id,))

        record = cursor.fetchone()

        if not record:
            session.pop("otp_verified_request_id", None)
            flash("Your verification has expired. Please start again.")
            return redirect(url_for("forgot_password"))

        if request.method == "GET":
            return render_template(
                "reset_password.html",
                csrf_token=get_reset_csrf_token()
            )

        if not valid_reset_csrf_token():
            flash("Invalid request. Please try again.")
            return redirect(url_for("set_new_password"))

        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        error = validate_new_password(password, confirm_password)
        if error:
            flash(error)
            return render_template(
                "reset_password.html",
                csrf_token=get_reset_csrf_token()
            )

        finish_password_reset(cursor, record["user_id"], password)
        connection.commit()

        session.clear()
        flash("Password changed successfully! Please sign in.")
        return redirect(url_for("login"))

    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Setting new password failed.")
        flash("Unable to reset your password. Please try again.")
        return redirect(url_for("forgot_password"))

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()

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

    cursor.execute("""
        SELECT *
        FROM products
        WHERE category = %s
        ORDER BY id
    """, (category,))

    products = cursor.fetchall()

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

    try:
        cursor.execute("""
            SELECT *
            FROM products
            ORDER BY
                CASE
                    WHEN category = 'Flowers' THEN 1
                    WHEN category = 'Candles' THEN 2
                    WHEN category = 'Bouquets' THEN 3
                    ELSE 4
                END,
                id DESC
        """)

        products = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "seller_dashboard.html",
        products=products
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

# ---------------- SELLER-REQUIRED ----------------
@app.route("/seller-products/toggle/<int:product_id>", methods=["POST"])
@seller_required
def toggle_product(product_id):

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            UPDATE products
            SET is_active = IF(is_active = 1, 0, 1)
            WHERE id = %s
        """, (product_id,))

        connection.commit()

        if cursor.rowcount:
            flash("Product availability updated.")
        else:
            flash("Product not found.")

    except Exception:
        connection.rollback()
        app.logger.exception("Could not change product status")
        flash("Unable to update product status.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("seller_dashboard"))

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
    return render_template("contact.html")

# ---------------- SELLER ORDER MANAGEMENT ----------------

@app.route("/seller/orders")
@seller_required
def seller_orders():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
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

        pending_orders = []
        completed_orders = []

        for order in all_orders:

            if order["order_status"] == "Completed":
                completed_orders.append(order)
            else:
                pending_orders.append(order)

        # Get order products
        cursor.execute("""
            SELECT *
            FROM order_items
            ORDER BY id
        """)

        all_items = cursor.fetchall()

        items_by_order = {}

        for item in all_items:
            items_by_order.setdefault(
                item["order_id"], []
            ).append(item)

        # Get customization requests
        cursor.execute("""
            SELECT *
            FROM customization_requests
            ORDER BY id DESC
        """)

        customization_requests = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "seller_orders.html",
        pending_orders=pending_orders,
        completed_orders=completed_orders,
        items_by_order=items_by_order,
        customization_requests=customization_requests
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
        return redirect(url_for("seller_orders"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id FROM orders WHERE id = %s",
            (order_id,)
        )

        order = cursor.fetchone()

        if not order:
            flash("Order not found.")
            return redirect(url_for("seller_orders"))

        cursor.execute("""
            INSERT INTO order_tracking
            (order_id, status, note)
            VALUES (%s, %s, %s)
        """, (order_id, status, note))

        cursor.execute("""
            UPDATE orders
            SET order_status = %s
            WHERE id = %s
        """, (status, order_id))

        connection.commit()

        flash("Order progress updated successfully!")

    except Exception:
        connection.rollback()
        app.logger.exception("Order stage update failed")
        flash("Unable to update order progress.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("seller_orders"))


# ---------------- UPLOAD FINISHED PRODUCT PHOTO ----------------

@app.route(
    "/seller/orders/photo/<int:order_id>",
    methods=["POST"]
)
@seller_required
def upload_order_photo(order_id):

    image_file = request.files.get("photo")

    if not image_file or not image_file.filename:
        flash("Please select a product photo.")
        return redirect(url_for("seller_orders"))

    if not allowed_order_image(image_file.filename):
        flash("Only PNG, JPG, JPEG and WEBP images are allowed.")
        return redirect(url_for("seller_orders"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id FROM orders WHERE id = %s",
            (order_id,)
        )

        order = cursor.fetchone()

        if not order:
            flash("Order not found.")
            return redirect(url_for("seller_orders"))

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
            "Finished product photo uploaded.",
            photo_path
        ))

        cursor.execute("""
            UPDATE orders
            SET order_status = 'Photo Sent'
            WHERE id = %s
        """, (order_id,))

        connection.commit()

        flash("Product photo uploaded successfully!")

    except Exception:
        connection.rollback()
        app.logger.exception("Order photo upload failed")
        flash("Unable to upload product photo.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("seller_orders"))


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

    if not courier_name and not tracking_number:
        flash("Enter courier or tracking information.")
        return redirect(url_for("seller_orders"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id FROM orders WHERE id = %s",
            (order_id,)
        )

        if not cursor.fetchone():
            flash("Order not found.")
            return redirect(url_for("seller_orders"))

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
            "Order dispatched.",
            courier_name,
            tracking_number
        ))

        cursor.execute("""
            UPDATE orders
            SET order_status = 'Sent'
            WHERE id = %s
        """, (order_id,))

        connection.commit()

        flash("Dispatch information saved!")

    except Exception:
        connection.rollback()
        app.logger.exception("Dispatch update failed")
        flash("Unable to save dispatch information.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("seller_orders"))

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

    return render_template("my_orders.html", orders=orders)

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

# ---------------- ORDER PHOTO UPLOAD ----------------

ORDER_UPLOAD_FOLDER = os.path.join(
    app.static_folder,
    "uploads",
    "orders"
)

os.makedirs(ORDER_UPLOAD_FOLDER, exist_ok=True)

ORDER_ALLOWED_EXTENSIONS = {
    "png", "jpg", "jpeg", "webp"
}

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
        and filename.rsplit(".", 1)[1].lower()
        in ORDER_ALLOWED_EXTENSIONS
    )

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
        return redirect(url_for("contact"))

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        # Confirm this order belongs to the logged-in customer.
        cursor.execute("""
            SELECT id
            FROM orders
            WHERE order_number = %s
              AND customer_id = %s
        """, (
            order_number,
            session["user_id"]
        ))

        order = cursor.fetchone()

        if not order:
            flash("Order not found in your account.")
            return redirect(url_for("contact"))

        cursor.execute("""
            INSERT INTO customization_requests
            (order_id, product, colours, details)
            VALUES (%s, %s, %s, %s)
        """, (
            order_number,
            product,
            colours,
            details
        ))

        connection.commit()

        flash("Your customization request has been submitted!")

    except Exception:
        connection.rollback()
        app.logger.exception("Customization request failed")
        flash("Unable to submit your customization request.")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("contact"))

# ---------------- RUN APPLICATION ----------------
if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
