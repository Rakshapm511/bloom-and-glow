-- Safe, idempotent migration script for an EXISTING `bloom_glow` MySQL database.
-- It does NOT drop any tables, columns, or data.
-- Existing customers, sellers, products, orders, order_items, customization_requests,
-- and order_tracking records remain 100% intact.

USE bloom_glow;

-- 1. Safely add availability columns to `products` only if they do not exist yet.
SET @db_name = DATABASE();

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'products' AND COLUMN_NAME = 'is_active') = 0,
    'ALTER TABLE products ADD COLUMN is_active TINYINT(1) NOT NULL DEFAULT 1',
    'SELECT ''Column products.is_active already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'products' AND COLUMN_NAME = 'availability_reason') = 0,
    'ALTER TABLE products ADD COLUMN availability_reason VARCHAR(500) NULL',
    'SELECT ''Column products.availability_reason already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'products' AND COLUMN_NAME = 'availability_updated_at') = 0,
    'ALTER TABLE products ADD COLUMN availability_updated_at DATETIME NULL',
    'SELECT ''Column products.availability_updated_at already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'products' AND COLUMN_NAME = 'availability_updated_by') = 0,
    'ALTER TABLE products ADD COLUMN availability_updated_by INT NULL',
    'SELECT ''Column products.availability_updated_by already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- Add foreign key on products.availability_updated_by -> users(id) if not already present.
SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
     WHERE TABLE_SCHEMA = @db_name
       AND TABLE_NAME = 'products'
       AND COLUMN_NAME = 'availability_updated_by'
       AND REFERENCED_TABLE_NAME = 'users') = 0,
    'ALTER TABLE products ADD CONSTRAINT fk_products_avail_updated_by FOREIGN KEY (availability_updated_by) REFERENCES users(id) ON DELETE SET NULL',
    'SELECT ''FK products.availability_updated_by already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 2. Create product availability history table if it does not exist.
CREATE TABLE IF NOT EXISTS product_availability_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    previous_status TINYINT(1) NOT NULL,
    new_status TINYINT(1) NOT NULL,
    reason VARCHAR(500) NOT NULL,
    seller_id INT NOT NULL,
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_avail_hist_product
        FOREIGN KEY (product_id)
        REFERENCES products(id)
        ON DELETE CASCADE,
    CONSTRAINT fk_avail_hist_seller
        FOREIGN KEY (seller_id)
        REFERENCES users(id)
        ON DELETE RESTRICT,
    INDEX idx_avail_hist_product_changed (product_id, changed_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3. Create password reset requests table if it does not exist.
CREATE TABLE IF NOT EXISTS password_reset_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    email VARCHAR(150) NOT NULL,
    token_hash VARCHAR(64) NOT NULL,
    otp_hash VARCHAR(255) NOT NULL,
    attempts INT NOT NULL DEFAULT 0,
    max_attempts INT NOT NULL DEFAULT 5,
    is_used TINYINT(1) NOT NULL DEFAULT 0,
    expires_at DATETIME NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    used_at DATETIME NULL,
    request_ip VARCHAR(45) NULL,

    UNIQUE KEY uq_pwd_reset_token_hash (token_hash),
    INDEX idx_pwd_reset_email_created (email, created_at),
    CONSTRAINT fk_pwd_reset_user
        FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3b. If an older `password_reset_requests` table already existed, safely add any missing columns.
SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'password_reset_requests' AND COLUMN_NAME = 'email') = 0,
    'ALTER TABLE password_reset_requests ADD COLUMN email VARCHAR(150) NOT NULL DEFAULT ''''',
    'SELECT ''Column password_reset_requests.email already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'password_reset_requests' AND COLUMN_NAME = 'attempts') = 0,
    'ALTER TABLE password_reset_requests ADD COLUMN attempts INT NOT NULL DEFAULT 0',
    'SELECT ''Column password_reset_requests.attempts already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'password_reset_requests' AND COLUMN_NAME = 'max_attempts') = 0,
    'ALTER TABLE password_reset_requests ADD COLUMN max_attempts INT NOT NULL DEFAULT 5',
    'SELECT ''Column password_reset_requests.max_attempts already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'password_reset_requests' AND COLUMN_NAME = 'is_used') = 0,
    'ALTER TABLE password_reset_requests ADD COLUMN is_used TINYINT(1) NOT NULL DEFAULT 0',
    'SELECT ''Column password_reset_requests.is_used already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'password_reset_requests' AND COLUMN_NAME = 'used_at') = 0,
    'ALTER TABLE password_reset_requests ADD COLUMN used_at DATETIME NULL',
    'SELECT ''Column password_reset_requests.used_at already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'password_reset_requests' AND COLUMN_NAME = 'request_ip') = 0,
    'ALTER TABLE password_reset_requests ADD COLUMN request_ip VARCHAR(45) NULL',
    'SELECT ''Column password_reset_requests.request_ip already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 4. Add helpful index on customization_requests.order_id for faster lookup inside orders.
SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS
     WHERE TABLE_SCHEMA = @db_name
       AND TABLE_NAME = 'customization_requests'
       AND INDEX_NAME = 'idx_custom_req_order_id') = 0,
    'ALTER TABLE customization_requests ADD INDEX idx_custom_req_order_id (order_id)',
    'SELECT ''Index idx_custom_req_order_id already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

-- 5. Category-wise availability control
CREATE TABLE IF NOT EXISTS category_availability (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category VARCHAR(100) NOT NULL UNIQUE,
    is_available TINYINT(1) NOT NULL DEFAULT 1,
    reason VARCHAR(500) NULL,
    updated_by INT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_cat_avail_user
        FOREIGN KEY (updated_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT IGNORE INTO category_availability (category, is_available)
VALUES ('Flowers', 1), ('Candles', 1), ('Bouquets', 1);

-- 6. Custom bouquet requests
CREATE TABLE IF NOT EXISTS custom_bouquet_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    request_code VARCHAR(32) NOT NULL UNIQUE,
    user_id INT NULL,
    customer_name VARCHAR(150) NOT NULL,
    email VARCHAR(150) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    description TEXT NOT NULL,
    preferred_flowers VARCHAR(255) NULL,
    preferred_colours VARCHAR(255) NULL,
    budget DECIMAL(10,2) NULL,
    delivery_date DATE NULL,
    additional_instructions TEXT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'Pending',
    quoted_price DECIMAL(10,2) NULL,
    seller_response TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_cbq_user (user_id),
    INDEX idx_cbq_status (status),
    CONSTRAINT fk_cbq_user
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 7. Custom bouquet reference images
CREATE TABLE IF NOT EXISTS custom_bouquet_images (
    id INT AUTO_INCREMENT PRIMARY KEY,
    request_id INT NOT NULL,
    image_path VARCHAR(255) NOT NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_cbq_img_req (request_id),
    CONSTRAINT fk_cbq_img_req
        FOREIGN KEY (request_id) REFERENCES custom_bouquet_requests(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 8. Custom bouquet seller responses
CREATE TABLE IF NOT EXISTS custom_bouquet_responses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    request_id INT NOT NULL,
    seller_id INT NULL,
    status VARCHAR(50) NOT NULL,
    quoted_price DECIMAL(10,2) NULL,
    message TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_cbq_resp_req (request_id),
    CONSTRAINT fk_cbq_resp_req
        FOREIGN KEY (request_id) REFERENCES custom_bouquet_requests(id) ON DELETE CASCADE,
    CONSTRAINT fk_cbq_resp_seller
        FOREIGN KEY (seller_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 9. Customer notifications
CREATE TABLE IF NOT EXISTS customer_notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    type VARCHAR(50) NOT NULL DEFAULT 'info',
    is_read TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_cust_notif_user (user_id, created_at),
    CONSTRAINT fk_cust_notif_user
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 10. Add product_category and quantity to custom_bouquet_requests for all-category custom requests
SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'custom_bouquet_requests' AND COLUMN_NAME = 'product_category') = 0,
    'ALTER TABLE custom_bouquet_requests ADD COLUMN product_category VARCHAR(50) NOT NULL DEFAULT ''Bouquets''',
    'SELECT ''Column custom_bouquet_requests.product_category already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

SET @sql = IF(
    (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
     WHERE TABLE_SCHEMA = @db_name AND TABLE_NAME = 'custom_bouquet_requests' AND COLUMN_NAME = 'quantity') = 0,
    'ALTER TABLE custom_bouquet_requests ADD COLUMN quantity INT NOT NULL DEFAULT 1',
    'SELECT ''Column custom_bouquet_requests.quantity already exists'' AS info'
);
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;
