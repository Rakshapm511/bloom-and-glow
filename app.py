import os
import json
import mysql.connector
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

ALLOWED_IMAGE_EXTENSIONS = {
    "png", "jpg", "jpeg", "webp"
}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_image(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower()
        in ALLOWED_IMAGE_EXTENSIONS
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
                return redirect(url_for("seller_products"))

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
def seller_products():

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT *
            FROM products
            ORDER BY id DESC
        """)

        products = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "seller_products.html",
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
        return redirect(url_for("seller_products"))

    if (
        not name or category not in ["Flowers", "Candles", "Bouquets"]
        or price < 0 or stock < 0
    ):
        flash("Please enter valid product details.")
        return redirect(url_for("seller_products"))

    image_file = request.files.get("image")
    image_path = None

    if image_file and image_file.filename:

        if not allowed_image(image_file.filename):
            flash("Only PNG, JPG, JPEG and WEBP images are allowed.")
            return redirect(url_for("seller_products"))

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

    return redirect(url_for("seller_products"))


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
        return redirect(url_for("seller_products"))

    if (
        not name
        or category not in ["Flowers", "Candles", "Bouquets"]
        or price < 0
        or stock < 0
    ):
        flash("Please enter valid product details.")
        return redirect(url_for("seller_products"))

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
            return redirect(url_for("seller_products"))

        image_path = existing["image"]
        image_file = request.files.get("image")

        if image_file and image_file.filename:

            if not allowed_image(image_file.filename):
                flash("Invalid image format.")
                return redirect(url_for("seller_products"))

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

    return redirect(url_for("seller_products"))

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

    return redirect(url_for("seller_products"))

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


# ---------------- CUSTOMIZATION REQUEST ----------------

@app.route("/customization-request", methods=["POST"])
def customization_request():

    order_id = request.form.get("order_id", "").strip()
    product = request.form.get("product", "").strip()
    colours = request.form.get("colours", "").strip()
    details = request.form.get("details", "").strip()

    if not order_id or not product or not colours:
        flash("Please fill in all required fields.")
        return redirect(url_for("contact"))

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO customization_requests
            (order_id, product, colours, details)
            VALUES (%s, %s, %s, %s)
        """, (order_id, product, colours, details))

        connection.commit()

        flash("Your customization request has been submitted!")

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
