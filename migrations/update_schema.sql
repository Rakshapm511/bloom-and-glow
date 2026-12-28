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
