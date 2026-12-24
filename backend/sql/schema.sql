-- StockSense AI - MySQL 8.0 Database Schema (Phase 2)
-- Run manually if you prefer explicit SQL provisioning over SQLAlchemy init_db.

CREATE DATABASE IF NOT EXISTS `stocksense_ai`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `stocksense_ai`;

CREATE TABLE IF NOT EXISTS `users` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `full_name` VARCHAR(150) NOT NULL,
  `email` VARCHAR(255) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `pk_users` PRIMARY KEY (`id`),
  CONSTRAINT `uq_users_email` UNIQUE (`email`),
  INDEX `ix_users_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `businesses` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `business_name` VARCHAR(180) NOT NULL,
  `business_type` VARCHAR(100) NULL DEFAULT 'Retail',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `pk_businesses` PRIMARY KEY (`id`),
  INDEX `ix_businesses_user_id` (`user_id`),
  CONSTRAINT `fk_businesses_user_id_users`
    FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `products` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `business_id` INT NOT NULL,
  `product_name` VARCHAR(200) NOT NULL,
  `sku` VARCHAR(100) NOT NULL,
  `category` VARCHAR(120) NULL,
  `selling_price` DECIMAL(12, 2) NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `pk_products` PRIMARY KEY (`id`),
  CONSTRAINT `uq_products_business_sku` UNIQUE (`business_id`, `sku`),
  INDEX `ix_products_business_id` (`business_id`),
  INDEX `ix_products_sku` (`sku`),
  INDEX `ix_products_category` (`category`),
  INDEX `ix_products_business_category` (`business_id`, `category`),
  CONSTRAINT `fk_products_business_id_businesses`
    FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `customers` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `business_id` INT NOT NULL,
  `customer_name` VARCHAR(150) NOT NULL,
  `email` VARCHAR(255) NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `pk_customers` PRIMARY KEY (`id`),
  INDEX `ix_customers_business_id` (`business_id`),
  INDEX `ix_customers_email` (`email`),
  INDEX `ix_customers_business_email` (`business_id`, `email`),
  CONSTRAINT `fk_customers_business_id_businesses`
    FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `sales` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `business_id` INT NOT NULL,
  `invoice_number` VARCHAR(100) NOT NULL,
  `invoice_date` DATE NOT NULL,
  `total_amount` DECIMAL(14, 2) NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `pk_sales` PRIMARY KEY (`id`),
  CONSTRAINT `uq_sales_business_invoice` UNIQUE (`business_id`, `invoice_number`),
  INDEX `ix_sales_business_id` (`business_id`),
  INDEX `ix_sales_invoice_number` (`invoice_number`),
  INDEX `ix_sales_invoice_date` (`invoice_date`),
  INDEX `ix_sales_business_date` (`business_id`, `invoice_date`),
  CONSTRAINT `fk_sales_business_id_businesses`
    FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `sale_items` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `sale_id` INT NOT NULL,
  `product_id` INT NOT NULL,
  `quantity` INT NOT NULL,
  `unit_price` DECIMAL(12, 2) NOT NULL,
  CONSTRAINT `pk_sale_items` PRIMARY KEY (`id`),
  INDEX `ix_sale_items_sale_id` (`sale_id`),
  INDEX `ix_sale_items_product_id` (`product_id`),
  CONSTRAINT `fk_sale_items_sale_id_sales`
    FOREIGN KEY (`sale_id`) REFERENCES `sales` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_sale_items_product_id_products`
    FOREIGN KEY (`product_id`) REFERENCES `products` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `inventory` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `business_id` INT NOT NULL,
  `product_id` INT NOT NULL,
  `opening_stock` INT NOT NULL DEFAULT 0,
  `current_stock` INT NOT NULL DEFAULT 0,
  `minimum_stock` INT NOT NULL DEFAULT 0,
  `lead_time_days` INT NULL,
  `safety_stock_override` INT NULL,
  `reorder_quantity` INT NULL,
  `unit_cost` DECIMAL(12, 2) NULL,
  `supplier_name` VARCHAR(180) NULL,
  `supplier_contact` VARCHAR(180) NULL,
  `data_source` VARCHAR(40) NOT NULL DEFAULT 'manual',
  `stock_as_of_date` DATE NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT `pk_inventory` PRIMARY KEY (`id`),
  CONSTRAINT `uq_inventory_business_product` UNIQUE (`business_id`, `product_id`),
  INDEX `ix_inventory_business_id` (`business_id`),
  INDEX `ix_inventory_product_id` (`product_id`),
  CONSTRAINT `fk_inventory_business_id_businesses`
    FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_inventory_product_id_products`
    FOREIGN KEY (`product_id`) REFERENCES `products` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `upload_history` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `business_id` INT NOT NULL,
  `file_name` VARCHAR(255) NOT NULL,
  `upload_status` VARCHAR(50) NOT NULL DEFAULT 'pending',
  `file_type` VARCHAR(20) NULL,
  `file_size_bytes` INT NULL,
  `original_file_path` VARCHAR(500) NULL,
  `total_rows` INT NOT NULL DEFAULT 0,
  `ordinary_sales_rows` INT NOT NULL DEFAULT 0,
  `cancellation_rows` INT NOT NULL DEFAULT 0,
  `quarantined_rows` INT NOT NULL DEFAULT 0,
  `duplicate_rows` INT NOT NULL DEFAULT 0,
  `missing_customer_rows` INT NOT NULL DEFAULT 0,
  `detected_columns_json` JSON NULL,
  `column_mapping_json` JSON NULL,
  `quality_report_json` JSON NULL,
  `cleaning_decisions_json` JSON NULL,
  `cleaning_log_json` JSON NULL,
  `error_message` TEXT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT `pk_upload_history` PRIMARY KEY (`id`),
  INDEX `ix_upload_history_business_id` (`business_id`),
  INDEX `ix_upload_history_upload_status` (`upload_status`),
  INDEX `ix_upload_history_business_status` (`business_id`, `upload_status`),
  CONSTRAINT `fk_upload_history_business_id_businesses`
    FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `raw_transactions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `upload_id` INT NOT NULL,
  `business_id` INT NOT NULL,
  `row_number` INT NOT NULL,
  `raw_payload` JSON NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `pk_raw_transactions` PRIMARY KEY (`id`),
  INDEX `ix_raw_transactions_upload_id` (`upload_id`),
  INDEX `ix_raw_transactions_business_id` (`business_id`),
  INDEX `ix_raw_transactions_upload_row` (`upload_id`, `row_number`),
  INDEX `ix_raw_transactions_business_upload` (`business_id`, `upload_id`),
  CONSTRAINT `fk_raw_transactions_upload_id_upload_history`
    FOREIGN KEY (`upload_id`) REFERENCES `upload_history` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_raw_transactions_business_id_businesses`
    FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `cleaned_transactions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `upload_id` INT NOT NULL,
  `business_id` INT NOT NULL,
  `raw_row_number` INT NOT NULL,
  `invoice_no` VARCHAR(100) NULL,
  `stock_code` VARCHAR(100) NULL,
  `description` VARCHAR(255) NULL,
  `quantity` INT NULL,
  `invoice_date` DATETIME NULL,
  `unit_price` DECIMAL(12, 2) NULL,
  `line_total` DECIMAL(14, 2) NULL,
  `customer_id` VARCHAR(100) NULL,
  `country` VARCHAR(120) NULL,
  `record_status` VARCHAR(40) NOT NULL,
  `is_cancellation` BOOLEAN NOT NULL DEFAULT FALSE,
  `is_duplicate` BOOLEAN NOT NULL DEFAULT FALSE,
  `is_missing_customer_id` BOOLEAN NOT NULL DEFAULT FALSE,
  `issue_flags` JSON NOT NULL,
  `cleaning_notes` TEXT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT `pk_cleaned_transactions` PRIMARY KEY (`id`),
  INDEX `ix_cleaned_transactions_upload_id` (`upload_id`),
  INDEX `ix_cleaned_transactions_business_id` (`business_id`),
  INDEX `ix_cleaned_transactions_record_status` (`record_status`),
  INDEX `ix_cleaned_tx_upload_status` (`upload_id`, `record_status`),
  INDEX `ix_cleaned_tx_business_upload` (`business_id`, `upload_id`),
  INDEX `ix_cleaned_tx_business_invoice` (`business_id`, `invoice_no`),
  INDEX `ix_cleaned_tx_biz_status_date` (`business_id`, `record_status`, `invoice_date`),
  INDEX `ix_cleaned_tx_biz_stock` (`business_id`, `stock_code`),
  INDEX `ix_cleaned_tx_biz_country` (`business_id`, `country`),
  CONSTRAINT `fk_cleaned_transactions_upload_id_upload_history`
    FOREIGN KEY (`upload_id`) REFERENCES `upload_history` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_cleaned_transactions_business_id_businesses`
    FOREIGN KEY (`business_id`) REFERENCES `businesses` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
