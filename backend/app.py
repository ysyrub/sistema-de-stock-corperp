from __future__ import annotations  # Habilita anotaciones modernas sin romper Python 3.10.

import os  # Lee variables de entorno para configurar base de datos y servidor.
import sqlite3  # Entrega una base local lista para usar sin instalar MySQL.
import uuid  # Genera folios unicos para ventas y tickets de retiro.
from datetime import date, datetime  # Normaliza fechas al responder JSON.
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP  # Mantiene montos exactos con cuatro decimales.
from pathlib import Path  # Resuelve rutas del backend y del frontend de forma portable.
from typing import Any, Iterable  # Documenta estructuras dinamicas usadas por Flask.

from flask import Flask, jsonify, request, send_from_directory  # Expone API REST y sirve la SPA.
from flask_cors import CORS  # Permite consumir el API desde archivo local, Vercel o localhost.
from werkzeug.security import generate_password_hash  # Crea hashes reales para usuarios demo.


BASE_DIR = Path(__file__).resolve().parent  # Carpeta absoluta del backend.
PROJECT_DIR = BASE_DIR.parent  # Carpeta raiz del proyecto Sistema de Stock CorpERP.
FRONTEND_DIR = PROJECT_DIR / "frontend"  # Carpeta desde la cual Flask sirve la SPA.
DECIMAL_SCALE = Decimal("0.0001")  # Escala fiscal y financiera exigida por la especificacion.
DB_ENGINE = os.getenv("CORPERP_DB_ENGINE", "sqlite").strip().lower()  # Motor por defecto para demo local.
SQLITE_PATH = Path(os.getenv("CORPERP_SQLITE_PATH", str(BASE_DIR / "corperp.sqlite3")))  # Archivo SQLite local.

app = Flask(__name__, static_folder=None)  # Desactiva static automatico para controlar rutas SPA.
CORS(app, resources={r"/api/*": {"origins": "*"}})  # Abre CORS solo para endpoints JSON.


def quantize_decimal(value: Any, field_name: str = "valor") -> Decimal:
    """Convierte un valor externo a Decimal(18,4) con redondeo estable."""
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} debe ser numerico") from exc
    return parsed.quantize(DECIMAL_SCALE, rounding=ROUND_HALF_UP)


def decimal_text(value: Any) -> str:
    """Serializa un monto Decimal con exactamente cuatro decimales."""
    return f"{quantize_decimal(value):.4f}"


def clean_value(value: Any) -> Any:
    """Convierte tipos de base de datos a valores compatibles con JSON."""
    if isinstance(value, Decimal):
        return f"{value.quantize(DECIMAL_SCALE, rounding=ROUND_HALF_UP):.4f}"
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def clean_row(row: Any) -> dict[str, Any] | None:
    """Normaliza filas SQLite o PyMySQL a diccionarios JSON-friendly."""
    if row is None:
        return None
    raw = dict(row)
    return {key: clean_value(value) for key, value in raw.items()}


def placeholder() -> str:
    """Entrega el marcador parametrizado correcto para SQLite o MySQL."""
    return "%s" if DB_ENGINE == "mysql" else "?"


def connect():
    """Abre una conexion transaccional al motor configurado."""
    if DB_ENGINE == "mysql":
        import pymysql
        from pymysql.cursors import DictCursor

        return pymysql.connect(
            host=os.getenv("CORPERP_DB_HOST", "127.0.0.1"),
            port=int(os.getenv("CORPERP_DB_PORT", "3306")),
            user=os.getenv("CORPERP_DB_USER", "root"),
            password=os.getenv("CORPERP_DB_PASSWORD", ""),
            database=os.getenv("CORPERP_DB_NAME", "corperp"),
            charset="utf8mb4",
            autocommit=False,
            cursorclass=DictCursor,
        )

    SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def execute(conn: Any, sql: str, params: Iterable[Any] = ()):
    """Ejecuta SQL parametrizado y devuelve el cursor activo."""
    cursor = conn.cursor()
    cursor.execute(sql, tuple(params))
    return cursor


def fetch_one(conn: Any, sql: str, params: Iterable[Any] = ()) -> dict[str, Any] | None:
    """Consulta una fila y la devuelve como diccionario limpio."""
    cursor = execute(conn, sql, params)
    return clean_row(cursor.fetchone())


def fetch_all(conn: Any, sql: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
    """Consulta varias filas y las devuelve como lista de diccionarios limpios."""
    cursor = execute(conn, sql, params)
    return [clean_row(row) for row in cursor.fetchall()]


def scalar(conn: Any, sql: str, params: Iterable[Any] = ()) -> int:
    """Lee un conteo entero desde la base activa."""
    row = fetch_one(conn, sql, params)
    return int(next(iter(row.values()))) if row else 0


def create_schema(conn: Any) -> None:
    """Crea las tablas core en SQLite o MySQL sin borrar datos existentes."""
    if DB_ENGINE == "mysql":
        schema = [
            """
            CREATE TABLE IF NOT EXISTS core_users (
                id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(80) NOT NULL UNIQUE,
                password_hash VARCHAR(255) NOT NULL,
                full_name VARCHAR(160) NOT NULL,
                role_name VARCHAR(40) NOT NULL,
                active TINYINT(1) NOT NULL DEFAULT 1,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_core_users_role (role_name)
            ) ENGINE=InnoDB
            """,
            """
            CREATE TABLE IF NOT EXISTS master_products (
                id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                barcode_number VARCHAR(50) NOT NULL UNIQUE,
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
                INDEX idx_master_products_sku (sku),
                INDEX idx_master_products_name (product_name)
            ) ENGINE=InnoDB
            """,
            """
            CREATE TABLE IF NOT EXISTS financial_kardex (
                id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                product_id BIGINT UNSIGNED NOT NULL,
                user_id BIGINT UNSIGNED NOT NULL,
                movement_type VARCHAR(40) NOT NULL,
                quantity_delta DECIMAL(18,4) NOT NULL,
                unit_cost DECIMAL(18,4) NOT NULL,
                stock_after DECIMAL(18,4) NOT NULL,
                reference_document VARCHAR(120) NOT NULL,
                audit_note VARCHAR(500) NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_financial_kardex_product (product_id),
                INDEX idx_financial_kardex_user (user_id),
                INDEX idx_financial_kardex_reference (reference_document),
                CONSTRAINT fk_kardex_product FOREIGN KEY (product_id) REFERENCES master_products(id),
                CONSTRAINT fk_kardex_user FOREIGN KEY (user_id) REFERENCES core_users(id)
            ) ENGINE=InnoDB
            """,
            """
            CREATE TABLE IF NOT EXISTS pos_sales_header (
                id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                sale_number VARCHAR(80) NOT NULL UNIQUE,
                customer_name VARCHAR(180) NOT NULL DEFAULT 'Cliente mostrador',
                customer_document VARCHAR(80) NOT NULL DEFAULT 'SIN-DOCUMENTO',
                payment_method VARCHAR(40) NOT NULL DEFAULT 'EFECTIVO',
                payment_status VARCHAR(20) NOT NULL DEFAULT 'PAGADO',
                subtotal DECIMAL(18,4) NOT NULL DEFAULT 0.0000,
                tax_total DECIMAL(18,4) NOT NULL DEFAULT 0.0000,
                grand_total DECIMAL(18,4) NOT NULL DEFAULT 0.0000,
                created_by BIGINT UNSIGNED NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_pos_sales_header_created_by (created_by),
                CONSTRAINT fk_sales_header_user FOREIGN KEY (created_by) REFERENCES core_users(id)
            ) ENGINE=InnoDB
            """,
            """
            CREATE TABLE IF NOT EXISTS pos_sales_detail (
                id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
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
                INDEX idx_pos_sales_detail_header (sale_header_id),
                INDEX idx_pos_sales_detail_product (product_id),
                CONSTRAINT fk_sales_detail_header FOREIGN KEY (sale_header_id) REFERENCES pos_sales_header(id),
                CONSTRAINT fk_sales_detail_product FOREIGN KEY (product_id) REFERENCES master_products(id)
            ) ENGINE=InnoDB
            """,
            """
            CREATE TABLE IF NOT EXISTS logistica_despacho (
                id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
                sale_header_id BIGINT UNSIGNED NOT NULL,
                codigo_retiro VARCHAR(80) NOT NULL UNIQUE,
                estado_autorizacion VARCHAR(40) NOT NULL,
                estado_entrega VARCHAR(40) NOT NULL DEFAULT 'EN_ALMACEN',
                fecha_despacho TIMESTAMP NULL DEFAULT NULL,
                delivered_by BIGINT UNSIGNED NULL DEFAULT NULL,
                salida_lote VARCHAR(80) NULL DEFAULT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_logistica_sale_header (sale_header_id),
                INDEX idx_logistica_estado (estado_autorizacion, estado_entrega),
                CONSTRAINT fk_logistica_sale_header FOREIGN KEY (sale_header_id) REFERENCES pos_sales_header(id),
                CONSTRAINT fk_logistica_delivered_by FOREIGN KEY (delivered_by) REFERENCES core_users(id)
            ) ENGINE=InnoDB
            """,
        ]
    else:
        schema = [
            """
            CREATE TABLE IF NOT EXISTS core_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL,
                role_name TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS master_products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                barcode_number TEXT NOT NULL UNIQUE,
                sku TEXT NOT NULL,
                product_name TEXT NOT NULL,
                unit TEXT NOT NULL DEFAULT 'UND',
                average_cost NUMERIC NOT NULL DEFAULT 0.0000,
                standard_price NUMERIC NOT NULL DEFAULT 0.0000,
                tax_rate NUMERIC NOT NULL DEFAULT 0.1000,
                safety_stock NUMERIC NOT NULL DEFAULT 0.0000,
                current_stock NUMERIC NOT NULL DEFAULT 0.0000,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_master_products_sku ON master_products (sku)",
            "CREATE INDEX IF NOT EXISTS idx_master_products_name ON master_products (product_name)",
            """
            CREATE TABLE IF NOT EXISTS financial_kardex (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                movement_type TEXT NOT NULL,
                quantity_delta NUMERIC NOT NULL,
                unit_cost NUMERIC NOT NULL,
                stock_after NUMERIC NOT NULL,
                reference_document TEXT NOT NULL,
                audit_note TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES master_products(id),
                FOREIGN KEY (user_id) REFERENCES core_users(id)
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_financial_kardex_product ON financial_kardex (product_id)",
            "CREATE INDEX IF NOT EXISTS idx_financial_kardex_reference ON financial_kardex (reference_document)",
            """
            CREATE TABLE IF NOT EXISTS pos_sales_header (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_number TEXT NOT NULL UNIQUE,
                customer_name TEXT NOT NULL DEFAULT 'Cliente mostrador',
                customer_document TEXT NOT NULL DEFAULT 'SIN-DOCUMENTO',
                payment_method TEXT NOT NULL DEFAULT 'EFECTIVO',
                payment_status TEXT NOT NULL DEFAULT 'PAGADO',
                subtotal NUMERIC NOT NULL DEFAULT 0.0000,
                tax_total NUMERIC NOT NULL DEFAULT 0.0000,
                grand_total NUMERIC NOT NULL DEFAULT 0.0000,
                created_by INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by) REFERENCES core_users(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS pos_sales_detail (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_header_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                barcode_snapshot TEXT NOT NULL,
                product_name_snapshot TEXT NOT NULL,
                quantity NUMERIC NOT NULL,
                frozen_sale_price NUMERIC NOT NULL,
                unit_cost_snapshot NUMERIC NOT NULL,
                tax_rate NUMERIC NOT NULL,
                line_subtotal NUMERIC NOT NULL,
                line_tax NUMERIC NOT NULL,
                line_total NUMERIC NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (sale_header_id) REFERENCES pos_sales_header(id),
                FOREIGN KEY (product_id) REFERENCES master_products(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS logistica_despacho (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_header_id INTEGER NOT NULL,
                codigo_retiro TEXT NOT NULL UNIQUE,
                estado_autorizacion TEXT NOT NULL,
                estado_entrega TEXT NOT NULL DEFAULT 'EN_ALMACEN',
                fecha_despacho TEXT NULL DEFAULT NULL,
                delivered_by INTEGER NULL DEFAULT NULL,
                salida_lote TEXT NULL DEFAULT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (sale_header_id) REFERENCES pos_sales_header(id),
                FOREIGN KEY (delivered_by) REFERENCES core_users(id)
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_logistica_estado ON logistica_despacho (estado_autorizacion, estado_entrega)",
        ]

    for statement in schema:
        execute(conn, statement)


def insert_ignore_sql(table: str, columns: list[str]) -> str:
    """Construye un INSERT idempotente para el motor activo."""
    verb = "INSERT IGNORE INTO" if DB_ENGINE == "mysql" else "INSERT OR IGNORE INTO"
    marks = ", ".join([placeholder()] * len(columns))
    names = ", ".join(columns)
    return f"{verb} {table} ({names}) VALUES ({marks})"


def seed_database(conn: Any) -> None:
    """Carga usuarios, productos y pedidos demo si la base esta vacia."""
    ph = placeholder()
    user_sql = insert_ignore_sql(
        "core_users",
        ["id", "username", "password_hash", "full_name", "role_name", "active"],
    )
    users = [
        (1, "admin", generate_password_hash("admin123"), "Direccion General Sistema de Stock CorpERP", "CEO_ADMIN", 1),
        (2, "almacen", generate_password_hash("almacen123"), "Jefe de Almacen", "ALMACENERO", 1),
        (3, "pos", generate_password_hash("pos123"), "Operador POS", "OPERADOR_POS", 1),
    ]
    for user in users:
        execute(conn, user_sql, user)

    product_sql = insert_ignore_sql(
        "master_products",
        [
            "id",
            "barcode_number",
            "sku",
            "product_name",
            "unit",
            "average_cost",
            "standard_price",
            "tax_rate",
            "safety_stock",
            "current_stock",
            "active",
        ],
    )
    products = [
        (1, "7501055310012", "BEB-AGUA-600", "Agua mineral Sistema de Stock 600 ml", "UND", "3.2500", "5.9000", "0.1000", "20.0000", "180.0000", 1),
        (2, "7501234567890", "CAF-GOURMET-250", "Cafe gourmet molido 250 g", "UND", "18.4000", "32.9000", "0.1000", "12.0000", "75.0000", 1),
        (3, "7790895000997", "LIM-DES-1L", "Desinfectante profesional 1 L", "UND", "9.8000", "17.5000", "0.1000", "15.0000", "96.0000", 1),
    ]
    for product in products:
        execute(conn, product_sql, product)

    if scalar(conn, "SELECT COUNT(*) AS total FROM financial_kardex") == 0:
        seeded_products = fetch_all(conn, "SELECT * FROM master_products ORDER BY id")
        for product in seeded_products:
            execute(
                conn,
                f"""
                INSERT INTO financial_kardex
                    (product_id, user_id, movement_type, quantity_delta, unit_cost, stock_after, reference_document, audit_note)
                VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
                """,
                (
                    product["id"],
                    1,
                    "ENTRADA_INICIAL",
                    product["current_stock"],
                    product["average_cost"],
                    product["current_stock"],
                    f"INI-{product['sku']}",
                    "Carga inicial auditada para ambiente demo",
                ),
            )

    if scalar(conn, "SELECT COUNT(*) AS total FROM pos_sales_header") == 0:
        execute(
            conn,
            f"""
            INSERT INTO pos_sales_header
                (id, sale_number, customer_name, customer_document, payment_method, payment_status, subtotal, tax_total, grand_total, created_by)
            VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
            """,
            (1, "WEB-000001", "Cliente autorizado demo", "CI-1001", "EFECTIVO", "PAGADO", "11.8000", "1.1800", "12.9800", 3),
        )
        execute(
            conn,
            f"""
            INSERT INTO pos_sales_header
                (id, sale_number, customer_name, customer_document, payment_method, payment_status, subtotal, tax_total, grand_total, created_by)
            VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
            """,
            (2, "WEB-000002", "Cliente pendiente demo", "CI-1002", "CREDITO", "PENDIENTE", "32.9000", "3.2900", "36.1900", 3),
        )
        product_one = fetch_one(conn, f"SELECT * FROM master_products WHERE barcode_number = {ph}", ("7501055310012",))
        product_two = fetch_one(conn, f"SELECT * FROM master_products WHERE barcode_number = {ph}", ("7501234567890",))
        if product_one:
            insert_sale_detail(conn, 1, product_one, Decimal("2.0000"))
        if product_two:
            insert_sale_detail(conn, 2, product_two, Decimal("1.0000"))

    logistics_sql = insert_ignore_sql(
        "logistica_despacho",
        ["id", "sale_header_id", "codigo_retiro", "estado_autorizacion", "estado_entrega"],
    )
    logistics = [
        (1, 1, "RET-1001-PAGADO", "AUTORIZADO_PAGADO", "EN_ALMACEN"),
        (2, 2, "RET-1002-PENDIENTE", "PENDIENTE_PAGO", "EN_ALMACEN"),
    ]
    for row in logistics:
        execute(conn, logistics_sql, row)


def bootstrap_database() -> None:
    """Prepara la base en el arranque de Flask."""
    conn = connect()
    try:
        create_schema(conn)
        seed_database(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def product_query(lock_for_update: bool = False) -> str:
    """Crea la consulta de producto con bloqueo real solo en MySQL."""
    ph = placeholder()
    suffix = " FOR UPDATE" if DB_ENGINE == "mysql" and lock_for_update else ""
    return f"SELECT * FROM master_products WHERE barcode_number = {ph} AND active = 1{suffix}"


def serialize_product(product: dict[str, Any]) -> dict[str, Any]:
    """Entrega el producto en el contrato publico del API."""
    return {
        "id": product["id"],
        "barcode_number": product["barcode_number"],
        "sku": product["sku"],
        "product_name": product["product_name"],
        "unit": product["unit"],
        "average_cost": decimal_text(product["average_cost"]),
        "standard_price": decimal_text(product["standard_price"]),
        "tax_rate": decimal_text(product["tax_rate"]),
        "safety_stock": decimal_text(product["safety_stock"]),
        "current_stock": decimal_text(product["current_stock"]),
    }


def calculate_line(product: dict[str, Any], quantity: Decimal) -> dict[str, Decimal]:
    """Calcula subtotal, impuesto, total y costo con precision decimal."""
    price = quantize_decimal(product["standard_price"], "precio")
    cost = quantize_decimal(product["average_cost"], "costo")
    tax_rate = quantize_decimal(product["tax_rate"], "iva")
    subtotal = (price * quantity).quantize(DECIMAL_SCALE, rounding=ROUND_HALF_UP)
    tax = (subtotal * tax_rate).quantize(DECIMAL_SCALE, rounding=ROUND_HALF_UP)
    total = (subtotal + tax).quantize(DECIMAL_SCALE, rounding=ROUND_HALF_UP)
    total_cost = (cost * quantity).quantize(DECIMAL_SCALE, rounding=ROUND_HALF_UP)
    return {"price": price, "cost": cost, "tax_rate": tax_rate, "subtotal": subtotal, "tax": tax, "total": total, "total_cost": total_cost}


def insert_sale_detail(conn: Any, sale_id: int, product: dict[str, Any], quantity: Decimal) -> dict[str, Any]:
    """Inserta detalle congelando precio y costo historico."""
    ph = placeholder()
    line = calculate_line(product, quantity)
    cursor = execute(
        conn,
        f"""
        INSERT INTO pos_sales_detail
            (sale_header_id, product_id, barcode_snapshot, product_name_snapshot, quantity, frozen_sale_price, unit_cost_snapshot, tax_rate, line_subtotal, line_tax, line_total)
        VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
        """,
        (
            sale_id,
            product["id"],
            product["barcode_number"],
            product["product_name"],
            decimal_text(quantity),
            decimal_text(line["price"]),
            decimal_text(line["cost"]),
            decimal_text(line["tax_rate"]),
            decimal_text(line["subtotal"]),
            decimal_text(line["tax"]),
            decimal_text(line["total"]),
        ),
    )
    return {
        "id": cursor.lastrowid,
        "barcode_number": product["barcode_number"],
        "product_name": product["product_name"],
        "quantity": decimal_text(quantity),
        "frozen_sale_price": decimal_text(line["price"]),
        "unit_cost_snapshot": decimal_text(line["cost"]),
        "tax_rate": decimal_text(line["tax_rate"]),
        "line_subtotal": decimal_text(line["subtotal"]),
        "line_tax": decimal_text(line["tax"]),
        "line_total": decimal_text(line["total"]),
        "line_cost": decimal_text(line["total_cost"]),
    }


def build_pickup_code(sale_number: str) -> str:
    """Construye un codigo imprimible para retiro y logistica."""
    suffix = uuid.uuid4().hex[:6].upper()
    compact = sale_number.replace("-", "")
    return f"RET-{compact}-{suffix}"


def build_sale_number() -> str:
    """Genera un folio legible con marca temporal y entropia corta."""
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    suffix = uuid.uuid4().hex[:4].upper()
    return f"WEB-{stamp}-{suffix}"


def find_dispatch(conn: Any, token: str) -> dict[str, Any] | None:
    """Busca un despacho por codigo de retiro, folio de venta o id de pedido."""
    ph = placeholder()
    cast_expr = "CAST(ld.sale_header_id AS CHAR)" if DB_ENGINE == "mysql" else "CAST(ld.sale_header_id AS TEXT)"
    cast_log = "CAST(ld.id AS CHAR)" if DB_ENGINE == "mysql" else "CAST(ld.id AS TEXT)"
    return fetch_one(
        conn,
        f"""
        SELECT
            ld.id,
            ld.sale_header_id,
            ld.codigo_retiro,
            ld.estado_autorizacion,
            ld.estado_entrega,
            ld.fecha_despacho,
            ld.delivered_by,
            ld.salida_lote,
            h.sale_number,
            h.customer_name,
            h.customer_document,
            h.payment_status,
            h.payment_method,
            h.grand_total
        FROM logistica_despacho ld
        JOIN pos_sales_header h ON h.id = ld.sale_header_id
        WHERE ld.codigo_retiro = {ph}
           OR h.sale_number = {ph}
           OR {cast_expr} = {ph}
           OR {cast_log} = {ph}
        LIMIT 1
        """,
        (token, token, token, token),
    )


@app.get("/api/health")
def health():
    """Informa que el backend esta vivo y listo para el frontend."""
    return jsonify({"status": "ok", "engine": DB_ENGINE, "time": datetime.now().isoformat(timespec="seconds")})


@app.get("/api/producto/<barcode>")
def get_product(barcode: str):
    """Retorna un articulo por codigo de barras."""
    conn = connect()
    try:
        product = fetch_one(conn, product_query(), (barcode.strip(),))
        if not product:
            return jsonify({"error": "Producto no encontrado", "barcode": barcode}), 404
        return jsonify({"product": serialize_product(product)})
    finally:
        conn.close()


@app.get("/api/productos")
def list_products():
    """Lista productos activos para prueba visual del POS."""
    conn = connect()
    try:
        products = fetch_all(conn, "SELECT * FROM master_products WHERE active = 1 ORDER BY product_name")
        return jsonify({"products": [serialize_product(product) for product in products]})
    finally:
        conn.close()


@app.post("/api/ventas")
def create_sale():
    """Procesa una venta POS completa con detalle, stock, kardex y retiro."""
    payload = request.get_json(silent=True) or {}
    raw_items = payload.get("items") or []
    if not raw_items:
        return jsonify({"error": "La venta requiere al menos un item"}), 400

    customer_name = str(payload.get("customer_name") or "Cliente mostrador").strip()[:180]
    customer_document = str(payload.get("customer_document") or "SIN-DOCUMENTO").strip()[:80]
    payment_method = str(payload.get("payment_method") or "EFECTIVO").strip().upper()[:40]
    payment_status = "PENDIENTE" if payment_method in {"CREDITO", "PENDIENTE"} else "PAGADO"
    created_by = int(payload.get("created_by") or 3)
    sale_number = build_sale_number()
    pickup_code = build_pickup_code(sale_number)

    conn = connect()
    try:
        ph = placeholder()
        subtotal = Decimal("0.0000")
        tax_total = Decimal("0.0000")
        grand_total = Decimal("0.0000")
        details: list[dict[str, Any]] = []
        prepared: list[tuple[dict[str, Any], Decimal, dict[str, Decimal], Decimal]] = []

        for item in raw_items:
            barcode = str(item.get("barcode_number") or item.get("barcode") or "").strip()
            quantity = quantize_decimal(item.get("quantity", "1"), "cantidad")
            if not barcode:
                raise ValueError("Cada item requiere barcode_number")
            if quantity <= 0:
                raise ValueError("La cantidad debe ser mayor a cero")
            product = fetch_one(conn, product_query(lock_for_update=True), (barcode,))
            if not product:
                raise ValueError(f"Producto no encontrado: {barcode}")
            stock_before = quantize_decimal(product["current_stock"], "stock")
            stock_after = (stock_before - quantity).quantize(DECIMAL_SCALE, rounding=ROUND_HALF_UP)
            if stock_after < 0:
                raise ValueError(f"Stock insuficiente para {product['product_name']}")
            line = calculate_line(product, quantity)
            subtotal += line["subtotal"]
            tax_total += line["tax"]
            grand_total += line["total"]
            prepared.append((product, quantity, line, stock_after))

        cursor = execute(
            conn,
            f"""
            INSERT INTO pos_sales_header
                (sale_number, customer_name, customer_document, payment_method, payment_status, subtotal, tax_total, grand_total, created_by)
            VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
            """,
            (
                sale_number,
                customer_name,
                customer_document,
                payment_method,
                payment_status,
                decimal_text(subtotal),
                decimal_text(tax_total),
                decimal_text(grand_total),
                created_by,
            ),
        )
        sale_id = cursor.lastrowid

        for product, quantity, line, stock_after in prepared:
            details.append(insert_sale_detail(conn, sale_id, product, quantity))
            execute(conn, f"UPDATE master_products SET current_stock = {ph} WHERE id = {ph}", (decimal_text(stock_after), product["id"]))
            execute(
                conn,
                f"""
                INSERT INTO financial_kardex
                    (product_id, user_id, movement_type, quantity_delta, unit_cost, stock_after, reference_document, audit_note)
                VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
                """,
                (
                    product["id"],
                    created_by,
                    "VENTA_POS",
                    decimal_text(-quantity),
                    decimal_text(line["cost"]),
                    decimal_text(stock_after),
                    sale_number,
                    "Salida inmutable generada desde POS web",
                ),
            )

        authorization = "AUTORIZADO_PAGADO" if payment_status == "PAGADO" else "PENDIENTE_PAGO"
        execute(
            conn,
            f"""
            INSERT INTO logistica_despacho
                (sale_header_id, codigo_retiro, estado_autorizacion, estado_entrega)
            VALUES ({ph}, {ph}, {ph}, {ph})
            """,
            (sale_id, pickup_code, authorization, "EN_ALMACEN"),
        )
        conn.commit()
        return jsonify(
            {
                "sale": {
                    "id": sale_id,
                    "sale_number": sale_number,
                    "customer_name": customer_name,
                    "customer_document": customer_document,
                    "payment_method": payment_method,
                    "payment_status": payment_status,
                    "subtotal": decimal_text(subtotal),
                    "tax_total": decimal_text(tax_total),
                    "grand_total": decimal_text(grand_total),
                    "items": details,
                },
                "pickup": {
                    "codigo_retiro": pickup_code,
                    "estado_autorizacion": authorization,
                    "estado_entrega": "EN_ALMACEN",
                },
            }
        ), 201
    except ValueError as exc:
        conn.rollback()
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        conn.rollback()
        return jsonify({"error": "No se pudo procesar la venta", "detail": str(exc)}), 500
    finally:
        conn.close()


@app.get("/api/logistica/verificar/<token>")
def verify_dispatch(token: str):
    """Valida si un ticket o paquete esta autorizado para retiro."""
    conn = connect()
    try:
        dispatch = find_dispatch(conn, token.strip())
        if not dispatch:
            return jsonify({"error": "Pedido o paquete no encontrado"}), 404
        authorized = dispatch["estado_autorizacion"] == "AUTORIZADO_PAGADO"
        return jsonify({"authorized": authorized, "dispatch": dispatch})
    finally:
        conn.close()


@app.post("/api/logistica/despachar")
def dispatch_order():
    """Marca la entrega como despachada si la autorizacion es pagada."""
    payload = request.get_json(silent=True) or {}
    token = str(payload.get("token") or payload.get("codigo_retiro") or "").strip()
    delivered_by = int(payload.get("delivered_by") or 2)
    salida_lote = str(payload.get("salida_lote") or f"LOTE-{datetime.now().strftime('%Y%m%d%H%M')}").strip()[:80]
    if not token:
        return jsonify({"error": "Se requiere token o codigo_retiro"}), 400

    conn = connect()
    try:
        ph = placeholder()
        dispatch = find_dispatch(conn, token)
        if not dispatch:
            return jsonify({"error": "Pedido o paquete no encontrado"}), 404
        if dispatch["estado_autorizacion"] != "AUTORIZADO_PAGADO":
            return jsonify({"error": "Paquete retenido: pago pendiente", "dispatch": dispatch}), 409
        if dispatch["estado_entrega"] == "ENTREGADO_AL_CLIENTE":
            return jsonify({"message": "El paquete ya estaba entregado", "dispatch": dispatch}), 200

        execute(
            conn,
            f"""
            UPDATE logistica_despacho
            SET estado_entrega = {ph},
                fecha_despacho = CURRENT_TIMESTAMP,
                delivered_by = {ph},
                salida_lote = {ph}
            WHERE id = {ph}
            """,
            ("ENTREGADO_AL_CLIENTE", delivered_by, salida_lote, dispatch["id"]),
        )
        conn.commit()
        updated = find_dispatch(conn, token)
        return jsonify({"message": "Despacho autorizado y entregado", "dispatch": updated})
    except Exception as exc:
        conn.rollback()
        return jsonify({"error": "No se pudo despachar", "detail": str(exc)}), 500
    finally:
        conn.close()


@app.get("/")
def serve_index():
    """Sirve la SPA al abrir el backend en el navegador."""
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.get("/<path:asset_path>")
def serve_frontend_asset(asset_path: str):
    """Sirve CSS, JS y fallback SPA para rutas internas."""
    candidate = FRONTEND_DIR / asset_path
    if candidate.is_file():
        return send_from_directory(FRONTEND_DIR, asset_path)
    return send_from_directory(FRONTEND_DIR, "index.html")


bootstrap_database()


if __name__ == "__main__":
    host = os.getenv("CORPERP_HOST", "127.0.0.1")
    port = int(os.getenv("CORPERP_PORT", "5000"))
    debug = os.getenv("CORPERP_DEBUG", "1") == "1"
    app.run(host=host, port=port, debug=debug)
