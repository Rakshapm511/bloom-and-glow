
let cart = JSON.parse(localStorage.getItem("bloomCart")) || [];

// Convert older cart IDs such as "flower-1" into database IDs.
// Older cart entries without a valid product ID are discarded.
cart = cart
    .map(item => ({
        product_id: Number(
            item.product_id ||
            String(item.id || "").match(/\d+$/)?.[0] ||
            String(item.name || "").match(/^__invalid__$/)?.[0]
        ),
        name: item.name || "",
        price: Number(item.price || 0),
        image: item.image || "",
        quantity: Number(item.quantity || 1)
    }))
    .filter(item =>
        Number.isInteger(item.product_id) &&
        item.product_id > 0 &&
        Number.isInteger(item.quantity) &&
        item.quantity > 0
    );

function saveCart() {
    localStorage.setItem("bloomCart", JSON.stringify(cart));
    updateCartCount();
}

document.querySelectorAll(".add-cart-btn").forEach(button => {

    button.addEventListener("click", function () {

        const productId = Number(this.dataset.productId);

        if (!Number.isInteger(productId) || productId < 1) {
            showBloomAlert("Invalid product. Please refresh the page.");
            return;
        }

        const existingProduct = cart.find(
            item => item.product_id === productId
        );

        if (existingProduct) {
            existingProduct.quantity++;
        } else {
            cart.push({
                product_id: productId,
                name: this.dataset.name,
                price: Number(this.dataset.price),
                image: this.dataset.image,
                quantity: 1
            });
        }

        saveCart();
    });

});

function updateCartCount() {

    const count = cart.reduce(
        (total, item) => total + item.quantity,
        0
    );

    const cartCount = document.getElementById("cart-count");

    if (cartCount) {
        cartCount.innerText = count;
    }
}

saveCart();
