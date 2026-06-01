-- Sistema de Stock CorpERP - Fundamento Core.
-- Script MySQL 8+ para crear la base operativa del POS, inventario, kardex y logistica.
-- El backend Flask tambien puede trabajar con SQLite por defecto para pruebas locales rapidas.

CREATE DATABASE IF NOT EXISTS corperp
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE corperp;

CREATE TABLE IF NOT EXISTS core_users (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  username VARCHAR(80) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  full_name VARCHAR(160) NOT NULL,
  role_name ENUM('CEO_ADMIN','AUDITOR','GERENTE','ALMACENERO','OPERADOR_POS') NOT NULL,
  active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_core_users_username (username),
  KEY idx_core_users_role (role_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS master_products (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  barcode_number VARCHAR(50) NOT NULL,
  sku VARCHAR(60) NOT NULL,
  product_name VARCHAR(220) NOT NULL,
  unit VARCHAR(20) NOT NULL DEFAULT 'UND',
  average_cost DECIMAL(18,4) NOT NULL DEFAULT 0.0000,
  standard_price DECIMAL(18,4) NOT NULL DEFAULT 0.0000,
  tax_rate DECIMAL(8,4) NOT NULL DEFAULT 0.1000,
  safety_stock DECIMAL(18,4) NOT NULL DEFAULT 0.0000,
  current_stock DECIMAL(18,4) NOT NULL DEFAULT 0.0000,
  active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_master_products_barcode (barcode_number),
  KEY idx_master_products_sku (sku),
  KEY idx_master_products_name (product_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS financial_kardex (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  product_id BIGINT UNSIGNED NOT NULL,
  user_id BIGINT UNSIGNED NOT NULL,
  movement_type ENUM('ENTRADA_INICIAL','VENTA_POS','AJUSTE_AUDITADO') NOT NULL,
  quantity_delta DECIMAL(18,4) NOT NULL,
  unit_cost DECIMAL(18,4) NOT NULL,
  stock_after DECIMAL(18,4) NOT NULL,
  reference_document VARCHAR(120) NOT NULL,
  audit_note VARCHAR(500) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_financial_kardex_product (product_id),
  KEY idx_financial_kardex_user (user_id),
  KEY idx_financial_kardex_reference (reference_document),
  CONSTRAINT fk_kardex_product FOREIGN KEY (product_id) REFERENCES master_products(id),
  CONSTRAINT fk_kardex_user FOREIGN KEY (user_id) REFERENCES core_users(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pos_sales_header (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  sale_number VARCHAR(80) NOT NULL,
  customer_name VARCHAR(180) NOT NULL DEFAULT 'Cliente mostrador',
  customer_document VARCHAR(80) NOT NULL DEFAULT 'SIN-DOCUMENTO',
  payment_method VARCHAR(40) NOT NULL DEFAULT 'EFECTIVO',
  payment_status ENUM('PAGADO','PENDIENTE') NOT NULL DEFAULT 'PAGADO',
  subtotal DECIMAL(18,4) NOT NULL DEFAULT 0.0000,
  tax_total DECIMAL(18,4) NOT NULL DEFAULT 0.0000,
  grand_total DECIMAL(18,4) NOT NULL DEFAULT 0.0000,
  created_by BIGINT UNSIGNED NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_pos_sales_header_number (sale_number),
  KEY idx_pos_sales_header_created_by (created_by),
  CONSTRAINT fk_sales_header_user FOREIGN KEY (created_by) REFERENCES core_users(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pos_sales_detail (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  sale_header_id BIGINT UNSIGNED NOT NULL,
  product_id BIGINT UNSIGNED NOT NULL,
  barcode_snapshot VARCHAR(50) NOT NULL,
  product_name_snapshot VARCHAR(220) NOT NULL,
  quantity DECIMAL(18,4) NOT NULL,
  frozen_sale_price DECIMAL(18,4) NOT NULL,
  unit_cost_snapshot DECIMAL(18,4) NOT NULL,
  tax_rate DECIMAL(8,4) NOT NULL,
  line_subtotal DECIMAL(18,4) NOT NULL,
  line_tax DECIMAL(18,4) NOT NULL,
  line_total DECIMAL(18,4) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_pos_sales_detail_header (sale_header_id),
  KEY idx_pos_sales_detail_product (product_id),
  CONSTRAINT fk_sales_detail_header FOREIGN KEY (sale_header_id) REFERENCES pos_sales_header(id),
  CONSTRAINT fk_sales_detail_product FOREIGN KEY (product_id) REFERENCES master_products(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS logistica_despacho (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  sale_header_id BIGINT UNSIGNED NOT NULL,
  codigo_retiro VARCHAR(80) NOT NULL,
  estado_autorizacion ENUM('AUTORIZADO_PAGADO','PENDIENTE_PAGO') NOT NULL,
  estado_entrega ENUM('EN_ALMACEN','ENTREGADO_AL_CLIENTE') NOT NULL DEFAULT 'EN_ALMACEN',
  fecha_despacho TIMESTAMP NULL DEFAULT NULL,
  delivered_by BIGINT UNSIGNED NULL DEFAULT NULL,
  salida_lote VARCHAR(80) NULL DEFAULT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_logistica_codigo_retiro (codigo_retiro),
  KEY idx_logistica_sale_header (sale_header_id),
  KEY idx_logistica_estado (estado_autorizacion, estado_entrega),
  CONSTRAINT fk_logistica_sale_header FOREIGN KEY (sale_header_id) REFERENCES pos_sales_header(id),
  CONSTRAINT fk_logistica_delivered_by FOREIGN KEY (delivered_by) REFERENCES core_users(id)
) ENGINE=InnoDB;

INSERT INTO core_users (id, username, password_hash, full_name, role_name, active)
VALUES
  (1, 'admin', 'pbkdf2:sha256:600000$demo$usar-werkzeug-en-produccion', 'Direccion General Sistema de Stock CorpERP', 'CEO_ADMIN', 1),
  (2, 'almacen', 'pbkdf2:sha256:600000$demo$usar-werkzeug-en-produccion', 'Jefe de Almacen', 'ALMACENERO', 1),
  (3, 'pos', 'pbkdf2:sha256:600000$demo$usar-werkzeug-en-produccion', 'Operador POS', 'OPERADOR_POS', 1)
ON DUPLICATE KEY UPDATE username = VALUES(username);

INSERT INTO master_products (id, barcode_number, sku, product_name, unit, average_cost, standard_price, tax_rate, safety_stock, current_stock, active)
VALUES
  (1, '7501055310012', 'BEB-AGUA-600', 'Agua mineral Sistema de Stock 600 ml', 'UND', 3.2500, 5.9000, 0.1000, 20.0000, 180.0000, 1),
  (2, '7501234567890', 'CAF-GOURMET-250', 'Cafe gourmet molido 250 g', 'UND', 18.4000, 32.9000, 0.1000, 12.0000, 75.0000, 1),
  (3, '7790895000997', 'LIM-DES-1L', 'Desinfectante profesional 1 L', 'UND', 9.8000, 17.5000, 0.1000, 15.0000, 96.0000, 1)
ON DUPLICATE KEY UPDATE product_name = VALUES(product_name);

INSERT INTO financial_kardex (product_id, user_id, movement_type, quantity_delta, unit_cost, stock_after, reference_document, audit_note)
SELECT p.id, 1, 'ENTRADA_INICIAL', p.current_stock, p.average_cost, p.current_stock, CONCAT('INI-', p.sku), 'Carga inicial auditada para ambiente demo'
FROM master_products p
WHERE NOT EXISTS (
  SELECT 1
  FROM financial_kardex k
  WHERE k.product_id = p.id
    AND k.movement_type = 'ENTRADA_INICIAL'
);

INSERT INTO pos_sales_header (id, sale_number, customer_name, customer_document, payment_method, payment_status, subtotal, tax_total, grand_total, created_by)
VALUES
  (1, 'WEB-000001', 'Cliente autorizado demo', 'CI-1001', 'EFECTIVO', 'PAGADO', 11.8000, 1.1800, 12.9800, 3),
  (2, 'WEB-000002', 'Cliente pendiente demo', 'CI-1002', 'CREDITO', 'PENDIENTE', 32.9000, 3.2900, 36.1900, 3)
ON DUPLICATE KEY UPDATE sale_number = VALUES(sale_number);

INSERT INTO pos_sales_detail (sale_header_id, product_id, barcode_snapshot, product_name_snapshot, quantity, frozen_sale_price, unit_cost_snapshot, tax_rate, line_subtotal, line_tax, line_total)
SELECT 1, p.id, p.barcode_number, p.product_name, 2.0000, p.standard_price, p.average_cost, p.tax_rate, 11.8000, 1.1800, 12.9800
FROM master_products p
WHERE p.barcode_number = '7501055310012'
  AND NOT EXISTS (SELECT 1 FROM pos_sales_detail d WHERE d.sale_header_id = 1);

INSERT INTO pos_sales_detail (sale_header_id, product_id, barcode_snapshot, product_name_snapshot, quantity, frozen_sale_price, unit_cost_snapshot, tax_rate, line_subtotal, line_tax, line_total)
SELECT 2, p.id, p.barcode_number, p.product_name, 1.0000, p.standard_price, p.average_cost, p.tax_rate, 32.9000, 3.2900, 36.1900
FROM master_products p
WHERE p.barcode_number = '7501234567890'
  AND NOT EXISTS (SELECT 1 FROM pos_sales_detail d WHERE d.sale_header_id = 2);

INSERT INTO logistica_despacho (id, sale_header_id, codigo_retiro, estado_autorizacion, estado_entrega)
VALUES
  (1, 1, 'RET-1001-PAGADO', 'AUTORIZADO_PAGADO', 'EN_ALMACEN'),
  (2, 2, 'RET-1002-PENDIENTE', 'PENDIENTE_PAGO', 'EN_ALMACEN')
ON DUPLICATE KEY UPDATE codigo_retiro = VALUES(codigo_retiro);
