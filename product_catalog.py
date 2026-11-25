
PRODUCTS = {
    "flower-1": {
        "name": "Pretty Lily",
        "price": 250,
        "image": "images/1.jpg"
    },
    "flower-2": {
        "name": "Colorful Daisy Bouquet",
        "price": 150,
        "image": "images/flower.jpg"
    },
    "flower-3": {
        "name": "Pink Rose",
        "price": 200,
        "image": "images/2.jpg"
    },
    "flower-4": {
        "name": "Red Rose",
        "price": 200,
        "image": "images/3.jpg"
    },
    "flower-5": {
        "name": "Red & White Blossom",
        "price": 250,
        "image": "images/4.jpg"
    },
    "flower-6": {
        "name": "Christmas Star Flower",
        "price": 200,
        "image": "images/5.jpg"
    },
    "flower-7": {
        "name": "Pipe Cleaner Flower Kit",
        "price": 100,
        "image": "images/6.webp"
    },

    "candle-1": {
        "name": "Natural Aroma Candle Set",
        "price": 250,
        "image": "images/ca1.webp"
    },
    "candle-2": {
        "name": "Petal Glow - Decorative Flower Candle",
        "price": 100,
        "image": "images/ca2.jpg"
    },
    "candle-3": {
        "name": "Elegant Glow - Premium Decorative Candle",
        "price": 200,
        "image": "images/ca3.jpeg"
    },
    "candle-4": {
        "name": "Ombre Bliss - Two-Tone Gradient Pillar Candle",
        "price": 150,
        "image": "images/ca4.jpg"
    },
    "candle-5": {
        "name": "Rustic Elegance - Floral Decorated Pillar Candle",
        "price": 100,
        "image": "images/ca5.webp"
    },
    "candle-6": {
        "name": "Lotus Flower Candles",
        "price": 200,
        "image": "images/ca6.webp"
    },
    "candle-7": {
        "name": "Romantic Bliss - Strawberry Dessert Candle",
        "price": 450,
        "image": "images/ca7.jpg"
    },
    "candle-8": {
        "name": "Eternal Bloom - Personalized Flower Gel Candle",
        "price": 200,
        "image": "images/ca8.webp"
    },
    "candle-9": {
        "name": "Love Text - Personalized Decorative Candle",
        "price": 100,
        "image": "images/ca9.jpg"
    },
    "candle-10": {
        "name": "Sunshine Bliss - Decorative Sunflower Candle",
        "price": 150,
        "image": "images/ca10.webp"
    },

    "bouquet-1": {
        "name": "Romantic Bloom - Red Flower Bouquet",
        "price": 350,
        "image": "images/bo1.jpg"
    },
    "bouquet-2": {
        "name": "Sunshine Bloom - Sunflower Bouquet",
        "price": 350,
        "image": "images/bo2.jpg"
    },
    "bouquet-3": {
        "name": "Charming Mixed Flower Bouquet",
        "price": 450,
        "image": "images/bo3.jpg"
    },
    "bouquet-4": {
        "name": "Multicoloured Tulip Bouquet",
        "price": 1250,
        "image": "images/bo4.jpg"
    },
    "bouquet-5": {
        "name": "Mini Flower Keychains - 4 Combo",
        "price": 200,
        "image": "images/bo5.jpg"
    }
}

PRODUCTS_BY_NAME = {
    product["name"]: product_id
    for product_id, product in PRODUCTS.items()
}
