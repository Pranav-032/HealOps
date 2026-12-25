"""
╔══════════════════════════════════════════════════════════════════════════════╗
║              SHOPSTREAM — E-COMMERCE STOREFRONT (target_app_3)              ║
║                    HealOps Chaos Target v3.0  — 10 Archetypes               ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  Port  : 8082                                                                ║
║  Author: HealOps Engineering                                                 ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  EMBEDDED FAULTS (for HealOps demonstration):                               ║
║                                                                              ║
║  FAULT 1  — COUPON_ZERODIV    (line ~370) ZeroDivisionError in discount     ║
║  FAULT 2  — INVENTORY_RACE   (line ~420) Read-Modify-Write race condition   ║
║  FAULT 3  — SESSION_LEAK     (line ~460) Unbounded global list OOM leak     ║
║  FAULT 4  — KEYERROR_SCHEMA  (line ~490) Dict bracket-index KeyError crash  ║
║  FAULT 5  — DB_CONN_LEAK     (line ~540) sqlite3 connection never closed    ║
║  FAULT 6  — ENV_VAR_CRASH    (line ~580) os.environ[] missing key crash     ║
║  FAULT 7  — API_TIMEOUT      (line ~620) requests.get() with no timeout     ║
║  FAULT 8  — DB_DEADLOCK      (line ~660) Concurrent UPDATE without retry    ║
║  FAULT 9  — REDOS_CPU_SPIKE  (line ~700) Catastrophic regex backtracking    ║
║  FAULT 10 — N_PLUS_1_QUERY   (line ~740) N SQL queries inside a for-loop   ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""

import json
import logging
import os
import sqlite3
import time
import traceback
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

import requests
import uvicorn
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

# ─────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("shopstream")

# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────
SERVICE_NAME    = "target_app_3_shopstream"
PORT            = int(os.environ.get("SHOPSTREAM_PORT", 8082))
GATEWAY_URL     = "http://localhost:8000/api/v1/alerts/"
GATEWAY_CLEAR   = "http://localhost:8000/api/v1/alerts/clear-all"
WORKSPACE_ROOT  = os.path.dirname(os.path.abspath(__file__))
DB_PATH         = os.path.join(WORKSPACE_ROOT, "shopstream.db")
_FAULTY_BACKUP  = os.path.join(WORKSPACE_ROOT, ".main_faulty_backup.py")

# ─────────────────────────────────────────────
# ═══ PRODUCT CATALOG ═══
# Real inventory: SKU / name / price / image / stock / category / rating
# ─────────────────────────────────────────────
CATALOG: list[dict[str, Any]] = [
    # ── Laptops ──────────────────────────────────────────────────────────────
    {
        "sku": "LT-DELL-XPS15",
        "name": "Dell XPS 15 (2024) OLED Touch",
        "category": "Laptops",
        "price_inr": 189999,
        "price_usd": 2299,
        "stock": 12,
        "rating": 4.7,
        "review_count": 2341,
        "brand": "Dell",
        "specs_summary": "Intel Core i9-13900H · 32 GB DDR5 · 1 TB NVMe · RTX 4060",
        "specs": None,  # ← FAULT 11 SEED: NoneType object is not subscriptable
        "badge": "Best Seller",
        "image": "https://images.unsplash.com/photo-1593642632559-0c6d3fc62b89?w=600&auto=format&fit=crop",
    },
    {
        "sku": "LT-APPLE-MBP14",
        "name": "Apple MacBook Pro 14\" M3 Max",
        "category": "Laptops",
        "price_inr": 249900,
        "price_usd": 2999,
        "stock": 8,
        "rating": 4.9,
        "review_count": 5821,
        "brand": "Apple",
        "specs_summary": "M3 Max · 36 GB Unified RAM · 1 TB SSD · Liquid Retina XDR",
        "specs": {"dimensions": {"depth": "15.5 mm", "width": "312.6 mm", "height": "221.2 mm"}, "weight": "1.61 kg"},
        "badge": "Top Rated",
        "image": "https://images.unsplash.com/photo-1517336714731-489689fd1ca8?w=600&auto=format&fit=crop",
    },
    {
        "sku": "LT-ASUS-ROG",
        "name": "ASUS ROG Zephyrus G16 Gaming",
        "category": "Laptops",
        "price_inr": 149999,
        "price_usd": 1799,
        "stock": 5,
        "rating": 4.6,
        "review_count": 1102,
        "brand": "ASUS",
        "specs_summary": "Ryzen 9 7945HX · 16 GB DDR5 · 1 TB PCIe · RTX 4070",
        "specs": {"dimensions": {"depth": "16.4 mm", "width": "354.0 mm", "height": "246.0 mm"}, "weight": "1.85 kg"},
        "badge": "Gaming Pick",
        "image": "https://images.unsplash.com/photo-1603302576837-37561b2e2302?w=600&auto=format&fit=crop",
    },
    # ── Headphones ────────────────────────────────────────────────────────────
    {
        "sku": "HP-SONY-WH1000",
        "name": "Sony WH-1000XM5 ANC Headphones",
        "category": "Headphones",
        "price_inr": 29999,
        "price_usd": 349,
        "stock": 47,
        "rating": 4.8,
        "review_count": 9214,
        "brand": "Sony",
        "specs_summary": "30-Hr Battery · LDAC · Multipoint · AI Wind-Noise Cancellation",
        "specs": {"dimensions": {"depth": "72.0 mm", "width": "225.0 mm", "height": "264.0 mm"}, "weight": "250 g"},
        "badge": "Best Seller",
        "image": "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=600&auto=format&fit=crop",
    },
    {
        "sku": "HP-BOSE-QC45",
        "name": "Bose QuietComfort 45 Wireless",
        "category": "Headphones",
        "price_inr": 24990,
        "price_usd": 299,
        "stock": 33,
        "rating": 4.7,
        "review_count": 6703,
        "brand": "Bose",
        "specs_summary": "24-Hr Battery · Aware Mode · Balanced EQ · USB-C",
        "specs": {"dimensions": {"depth": "76.0 mm", "width": "184.0 mm", "height": "152.0 mm"}, "weight": "240 g"},
        "badge": "Editor's Choice",
        "image": "https://images.unsplash.com/photo-1546435770-a3e426bf472b?w=600&auto=format&fit=crop",
    },
    {
        "sku": "HP-APPLE-APMAX",
        "name": "Apple AirPods Max (USB-C) Midnight",
        "category": "Headphones",
        "price_inr": 59900,
        "price_usd": 549,
        "stock": 19,
        "rating": 4.6,
        "review_count": 3891,
        "brand": "Apple",
        "specs_summary": "H2 Chip · Spatial Audio · 20-Hr Battery · Adaptive Transparency",
        "specs": {"dimensions": {"depth": "83.4 mm", "width": "168.6 mm", "height": "187.3 mm"}, "weight": "384.8 g"},
        "badge": "Premium",
        "image": "https://images.unsplash.com/photo-1585386959984-a4155224a1ad?w=600&auto=format&fit=crop",
    },
    # ── Smartwatches ──────────────────────────────────────────────────────────
    {
        "sku": "SW-APPLE-W9PRO",
        "name": "Apple Watch Series 9 Pro Titanium",
        "category": "Smartwatches",
        "price_inr": 89900,
        "price_usd": 999,
        "stock": 15,
        "rating": 4.9,
        "review_count": 7231,
        "brand": "Apple",
        "specs_summary": "Double Tap · S9 SiP · Always-On Retina · Blood O₂ · ECG",
        "specs": {"dimensions": {"depth": "10.7 mm", "width": "38.0 mm", "height": "45.0 mm"}, "weight": "37.9 g"},
        "badge": "Top Rated",
        "image": "https://images.unsplash.com/photo-1434494878577-86c23bcb06b9?w=600&auto=format&fit=crop",
    },
    {
        "sku": "SW-SAMSUNG-GW6",
        "name": "Samsung Galaxy Watch 6 Classic 47mm",
        "category": "Smartwatches",
        "price_inr": 39999,
        "price_usd": 449,
        "stock": 28,
        "rating": 4.6,
        "review_count": 4102,
        "brand": "Samsung",
        "specs_summary": "Exynos W930 · Sapphire Glass · BioActive Sensor · 4G eSIM",
        "specs": {"dimensions": {"depth": "10.9 mm", "width": "46.5 mm", "height": "46.5 mm"}, "weight": "59.0 g"},
        "badge": "Android Pick",
        "image": "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=600&auto=format&fit=crop",
    },
    {
        "sku": "SW-GARMIN-FEN7",
        "name": "Garmin Fenix 7 Pro Solar GPS",
        "category": "Smartwatches",
        "price_inr": 79999,
        "price_usd": 899,
        "stock": 9,
        "rating": 4.8,
        "review_count": 2814,
        "brand": "Garmin",
        "specs_summary": "Solar Charging · Multi-GNSS · 22-Day Battery · Triathlon Mode",
        "specs": {"dimensions": {"depth": "14.5 mm", "width": "47.0 mm", "height": "47.0 mm"}, "weight": "79.0 g"},
        "badge": "Adventurer's Choice",
        "image": "https://images.unsplash.com/photo-1508057198894-247b23fe5ade?w=600&auto=format&fit=crop",
    },
    # ── Sneakers ─────────────────────────────────────────────────────────────
    {
        "sku": "SN-NIKE-AIR1",
        "name": "Nike Air Jordan 1 Retro High OG",
        "category": "Sneakers",
        "price_inr": 14995,
        "price_usd": 180,
        "stock": 41,
        "rating": 4.8,
        "review_count": 12903,
        "brand": "Nike",
        "specs_summary": "Full-Grain Leather · Nike Air Cushioning · Lace Closure · Sizes 6-13",
        "specs": {"dimensions": {"depth": "115.0 mm", "width": "205.0 mm", "height": "320.0 mm"}, "weight": "950 g"},
        "badge": "Iconic",
        "image": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600&auto=format&fit=crop",
    },
    {
        "sku": "SN-ADIDAS-UB23",
        "name": "Adidas Ultraboost 23 Running",
        "category": "Sneakers",
        "price_inr": 17999,
        "price_usd": 200,
        "stock": 36,
        "rating": 4.7,
        "review_count": 8413,
        "brand": "Adidas",
        "specs_summary": "Boost™ Midsole · Primeknit+ Upper · Continental™ Rubber · OrthoLite",
        "specs": {"dimensions": {"depth": "110.0 mm", "width": "195.0 mm", "height": "310.0 mm"}, "weight": "620 g"},
        "badge": "Runner's Pick",
        "image": "https://images.unsplash.com/photo-1608231387042-66d1773070a5?w=600&auto=format&fit=crop",
    },
    {
        "sku": "SN-NEW-992",
        "name": "New Balance 992 Made in USA",
        "category": "Sneakers",
        "price_inr": 19999,
        "price_usd": 230,
        "stock": 22,
        "rating": 4.9,
        "review_count": 3124,
        "brand": "New Balance",
        "specs_summary": "ENCAP® Midsole · Premium Suede/Mesh · USA Crafted · Dual-Width",
        "specs": {"dimensions": {"depth": "112.0 mm", "width": "200.0 mm", "height": "315.0 mm"}, "weight": "840 g"},
        "badge": "Collector's Item",
        "image": "https://images.unsplash.com/photo-1491553895911-0055eca6402d?w=600&auto=format&fit=crop",
    },
]

# Build a fast SKU → product lookup (mutable so stock_update can write to it)
INVENTORY: dict[str, dict[str, Any]] = {p["sku"]: dict(p) for p in CATALOG}

# ─────────────────────────────────────────────
# ═══ COUPON DATABASE ═══
# discount_factor=0 on SAVE100 / ZEROFEES is the intentional fault seed.
# ─────────────────────────────────────────────
COUPONS: dict[str, dict[str, Any]] = {
    "WELCOME10": {"type": "percentage", "value": 10,   "discount_factor": 10,  "min_order": 5000},
    "FLAT500":   {"type": "flat",       "value": 500,  "discount_factor": 500, "min_order": 2000},
    "TECH15":    {"type": "percentage", "value": 15,   "discount_factor": 15,  "min_order": 10000},
    "SAVE50":    {"type": "percentage", "value": 18,   "discount_factor": 18,  "min_order": 500},
    # ── FAULT 1 SEED ── discount_factor intentionally 0 (division by zero) ──
    "FLASH100":  {"type": "flash",      "value": 100,  "discount_factor": 0,   "min_order": 1000},
    "ZEROFEES":  {"type": "flash",      "value": 100,  "discount_factor": 0,   "min_order": 500},
}

# ─────────────────────────────────────────────
# ═══ FAULT 2 SEED — GLOBAL MUTABLE STATE ═══
# No threading.Lock; concurrent checkouts race on this dict.
# ─────────────────────────────────────────────
# (INVENTORY itself is used unguarded — see stock_update_unsafe())

# ─────────────────────────────────────────────
# ═══ FAULT 3 SEED — UNBOUNDED MEMORY LOG ═══
# Every GET /api/products appends; never evicted.
# ─────────────────────────────────────────────
ANALYTICS_STREAM: list[dict[str, Any]] = []   # ← THE LEAK
PRODUCT_VIEW_LOG = ANALYTICS_STREAM           # Backward-compat alias

# ─────────────────────────────────────────────
# SQLite — order persistence
# ─────────────────────────────────────────────

def _db_connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=10000;")
    return conn


def _row_to_product(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "sku": row["sku"],
        "name": row["name"],
        "category": row["category"],
        "price_inr": row["price_inr"],
        "price_usd": row["price_usd"],
        "stock": row["stock"],
        "rating": row["rating"],
        "review_count": row["review_count"],
        "brand": row["brand"],
        "specs_summary": row["specs_summary"],
        "specs": json.loads(row["specs_json"]) if row["specs_json"] else None,
        "badge": row["badge"],
        "image": row["image"],
    }


def _seed_inventory(conn: sqlite3.Connection, replace: bool = False) -> None:
    sql = (
        """INSERT OR REPLACE INTO inventory
           (sku, name, category, price_inr, price_usd, stock, rating, review_count,
            brand, specs_summary, specs_json, badge, image)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)"""
        if replace
        else """INSERT OR IGNORE INTO inventory
                (sku, name, category, price_inr, price_usd, stock, rating, review_count,
                 brand, specs_summary, specs_json, badge, image)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)"""
    )
    for p in CATALOG:
        specs_json = json.dumps(p["specs"]) if p.get("specs") is not None else None
        conn.execute(
            sql,
            (
                p["sku"],
                p["name"],
                p["category"],
                p["price_inr"],
                p["price_usd"],
                p["stock"],
                p["rating"],
                p["review_count"],
                p["brand"],
                p.get("specs_summary", ""),
                specs_json,
                p.get("badge", ""),
                p.get("image", ""),
            ),
        )


def _get_all_products_db() -> list[dict[str, Any]]:
    conn = _db_connect()
    try:
        rows = conn.execute("SELECT * FROM inventory ORDER BY rowid ASC").fetchall()
        return [_row_to_product(r) for r in rows]
    finally:
        conn.close()


def _get_product_db(sku: str) -> dict[str, Any] | None:
    conn = _db_connect()
    try:
        row = conn.execute("SELECT * FROM inventory WHERE sku = ?", (sku,)).fetchone()
        return _row_to_product(row) if row else None
    finally:
        conn.close()


def _get_stock_map_db() -> dict[str, int]:
    conn = _db_connect()
    try:
        rows = conn.execute("SELECT sku, stock FROM inventory").fetchall()
        return {r["sku"]: r["stock"] for r in rows}
    finally:
        conn.close()


def _init_db() -> None:
    conn = _db_connect()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id        TEXT PRIMARY KEY,
                customer_name   TEXT NOT NULL,
                email           TEXT NOT NULL,
                items_json      TEXT NOT NULL,
                coupon_code     TEXT,
                payment_method  TEXT NOT NULL,
                subtotal_inr    REAL NOT NULL,
                tax_inr         REAL NOT NULL,
                discount_inr    REAL NOT NULL,
                total_inr       REAL NOT NULL,
                status          TEXT NOT NULL DEFAULT 'CONFIRMED',
                created_at      TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS inventory (
                sku             TEXT PRIMARY KEY,
                name            TEXT NOT NULL,
                category        TEXT NOT NULL,
                price_inr       REAL NOT NULL,
                price_usd       REAL NOT NULL,
                stock           INTEGER NOT NULL,
                rating          REAL NOT NULL,
                review_count    INTEGER NOT NULL,
                brand           TEXT NOT NULL,
                specs_summary   TEXT,
                specs_json      TEXT,
                badge           TEXT,
                image           TEXT
            );
            CREATE TABLE IF NOT EXISTS inventory_log (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                sku             TEXT NOT NULL,
                qty_delta       INTEGER NOT NULL,
                order_id        TEXT,
                logged_at       TEXT NOT NULL
            );
        """)
        _seed_inventory(conn, replace=False)
        conn.commit()
    finally:
        conn.close()
    logger.info(f"[DB] Orders & inventory database (WAL) initialized at: {DB_PATH}")


# ─────────────────────────────────────────────
# Pydantic schemas
# ─────────────────────────────────────────────

class CartItem(BaseModel):
    sku:      str
    quantity: int = Field(..., ge=1)
    name:     str = ""
    price_inr: float = 0.0


class CheckoutRequest(BaseModel):
    customer_name:  str  = Field(..., min_length=2, max_length=120)
    email:          str  = Field(...)
    cart_items:     list[CartItem]
    coupon_code:    str | None = None
    payment_method: str = Field(default="UPI", pattern="^(UPI|CARD|NETBANKING|COD|WALLET)$")
    payment_payload: dict[str, Any] | None = None


# ─────────────────────────────────────────────
# Business Logic
# ─────────────────────────────────────────────

def compute_subtotal(cart_items: list[CartItem]) -> float:
    """Sums up the order subtotal from the authoritative SQLite inventory prices."""
    total = 0.0
    for item in cart_items:
        product = _get_product_db(item.sku)
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"SKU '{item.sku}' not found in catalog.",
            )
        total += product["price_inr"] * item.quantity
    return round(total, 2)


def calculate_discount(cart_total: float, coupon_code: str | None) -> float:
    """
    Applies a coupon discount to the cart total.

    ╔══════════════════════════════════════════════════════════════════════╗
    ║  FAULT 1 — COUPON_ZERODIV                                           ║
    ║  The marketing team registered FLASH100 / ZEROFEES with             ║
    ║  discount_factor = 0 (intended as "100% fee waiver" shorthand).     ║
    ║  This function divides cart_total by discount_factor to compute      ║
    ║  the fee_adjustment scaling without guarding against zero.           ║
    ║                                                                      ║
    ║  When a customer applies either flash coupon the server crashes with ║
    ║  ZeroDivisionError, returning HTTP 500 and breaking checkout.        ║
    ║                                                                      ║
    ║  Vulnerable line (marked below):                                     ║
    ║    fee_adjustment = cart_total / discount_multiplier                 ║
    ╚══════════════════════════════════════════════════════════════════════╝
    """
    if not coupon_code:
        return 0.0

    coupon = COUPONS.get(coupon_code.upper())
    if not coupon:
        return 0.0

    if cart_total < coupon.get("min_order", 0):
        return 0.0

    discount_multiplier = coupon.get("discount_factor", 0)

    # ══ BUG LINE — ZeroDivisionError when discount_factor == 0 ══════════
    fee_adjustment = cart_total / discount_multiplier           # ← FAULT 1
    # ════════════════════════════════════════════════════════════════════

    if coupon["type"] == "percentage":
        return round(cart_total * (coupon["value"] / 100), 2)
    elif coupon["type"] == "flat":
        return round(min(coupon["value"], cart_total), 2)
    elif coupon["type"] == "flash":
        # Flash coupons: discount scales inversely with fee_adjustment
        return round(min(fee_adjustment * 0.01, cart_total), 2)

    return 0.0


def stock_update_unsafe(cart_items: list[CartItem], order_id: str) -> None:
    """
    Atomically deducts purchased quantities from the shared SQLite `inventory` table
    using `BEGIN IMMEDIATE` and conditional `UPDATE ... WHERE stock >= ?` so concurrent
    requests across Node A (:8082) and Node B (:8084) stay synchronized and never oversell.
    """
    conn = _db_connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        for item in cart_items:
            sku = item.sku
            row = conn.execute(
                "SELECT stock FROM inventory WHERE sku = ?",
                (sku,),
            ).fetchone()
            if not row:
                continue

            cursor = conn.execute(
                "UPDATE inventory SET stock = stock - ? WHERE sku = ? AND stock >= ?",
                (item.quantity, sku, item.quantity),
            )
            if cursor.rowcount == 0:
                conn.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Insufficient stock for SKU '{sku}'. "
                           f"Available: {row['stock']}, Requested: {item.quantity}.",
                )

            conn.execute(
                "INSERT INTO inventory_log (sku, qty_delta, order_id, logged_at) VALUES (?,?,?,?)",
                (sku, -item.quantity, order_id, datetime.now(timezone.utc).isoformat()),
            )
        conn.commit()
    except HTTPException:
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def log_product_view(request: Request, products: list[dict]) -> None:
    """
    Tracks which product catalog was served per request for analytics.

    ╔══════════════════════════════════════════════════════════════════════╗
    ║  FAULT 3 — SESSION_LEAK (Unbounded Global List)                     ║
    ║                                                                      ║
    ║  Every call to GET /api/products appends a metadata snapshot dict   ║
    ║  (~4 KB) to the global PRODUCT_VIEW_LOG list. The list is never     ║
    ║  trimmed, cleared, or evicted.                                       ║
    ║                                                                      ║
    ║  At 1 req/s the process accumulates:                                 ║
    ║    ~14 MB/hour → ~336 MB/day → OOMKill within days on a 512 MB pod ║
    ║                                                                      ║
    ║  The correct fix is a fixed-size ring-buffer (collections.deque)    ║
    ║  or periodic eviction, neither of which is present here.            ║
    ╚══════════════════════════════════════════════════════════════════════╝
    """
    stock_map = _get_stock_map_db()
    # ══ BUG — unbounded append; no maxlen / eviction ════════════════════
    PRODUCT_VIEW_LOG.append({                                      # ← FAULT 3
        "timestamp":    datetime.now(timezone.utc).isoformat(),
        "client_ip":    request.client.host if request.client else "unknown",
        "user_agent":   request.headers.get("user-agent", ""),
        "product_count": len(products),
        "catalog_snapshot": [                    # ← each entry ~4 KB serialised
            {"sku": p["sku"], "stock": stock_map.get(p["sku"], p.get("stock", 0))}
            for p in products
        ],
        "request_id":   uuid.uuid4().hex,
    })
    # ════════════════════════════════════════════════════════════════════


# ─────────────────────────────────────────────
# FAULT 4 — KEYERROR_SCHEMA_CRASH
# Archetype: Schema Mismatch / Missing Dictionary Keys
# ─────────────────────────────────────────────

def process_payment_details(payment_data: dict) -> dict:
    """
    Extracts token, CVV and expiry from the incoming payment payload.

    ╔══════════════════════════════════════════════════════════════════════╗
    ║  FAULT 4 — KEYERROR_SCHEMA_CRASH                                    ║
    ║  Root Cause: Direct bracket-indexing into nested dicts without      ║
    ║  .get() fallback. When a client submits a payment payload with a    ║
    ║  missing 'payment_details' key (e.g. older mobile app version,      ║
    ║  malformed webhook, or dropped field during serialisation), Python   ║
    ║  raises an unhandled KeyError, crashing the endpoint with HTTP 500. ║
    ║                                                                      ║
    ║  Vulnerable line (marked below):                                    ║
    ║    token = payment_data['payment_details']['token']                 ║
    ╚══════════════════════════════════════════════════════════════════════╝
    """
    # ══ BUG LINE — direct key indexing; crashes if key is absent ════════
    token  = payment_data['payment_details']['token']              # ← FAULT 4
    # ════════════════════════════════════════════════════════════════════
    cvv    = payment_data['payment_details']['cvv']
    expiry = payment_data['payment_details']['expiry']
    return {"token": token, "cvv": cvv, "expiry": expiry, "verified": True}


# ─────────────────────────────────────────────
# FAULT 5 — DB_CONN_LEAK
# Archetype: Database Connection Pool Starvation
# ─────────────────────────────────────────────

def fetch_order_analytics_leaky() -> list:
    """
    Returns all orders for the analytics dashboard.

    ╔══════════════════════════════════════════════════════════════════════╗
    ║  FAULT 5 — DB_CONN_LEAK                                             ║
    ║  Root Cause: A raw sqlite3.connect() is opened without a            ║
    ║  context manager (with block) or try-finally close() call.          ║
    ║  Under moderate traffic, zombie connections accumulate, exhausting  ║
    ║  the file descriptor pool. Subsequent queries raise:                ║
    ║    OperationalError: "database is locked" / OS fd exhaustion.       ║
    ║                                                                      ║
    ║  Vulnerable line (marked below):                                    ║
    ║    conn = sqlite3.connect(DB_PATH)   <- never closed!               ║
    ╚══════════════════════════════════════════════════════════════════════╝
    """
    # ══ BUG LINE — connection opened but NEVER closed / context-managed ══
    conn = sqlite3.connect(DB_PATH)                            # <- FAULT 5
    # ════════════════════════════════════════════════════════════════════
    cursor = conn.cursor()
    results = cursor.execute(
        "SELECT order_id, customer_name, email, total_inr, created_at FROM orders ORDER BY created_at DESC"
    ).fetchall()
    # conn.close() intentionally omitted — this IS the bug
    return [
        {"order_id": r[0], "customer": r[1], "email": r[2], "total": r[3], "at": r[4]}
        for r in results
    ]


# ─────────────────────────────────────────────
# FAULT 6 — ENV_VAR_CRASH
# Archetype: Missing Environment Variables on Startup
# ─────────────────────────────────────────────

def read_payment_secret() -> str:
    """
    Reads the payment gateway API secret from the process environment.

    ╔══════════════════════════════════════════════════════════════════════╗
    ║  FAULT 6 — ENV_VAR_CRASH                                            ║
    ║  Root Cause: os.environ[] raises a KeyError the instant the key is  ║
    ║  absent — making this a hard crash with no fallback or graceful     ║
    ║  degradation. In production this causes CrashLoopBackOff because    ║
    ║  the container exits with exit code 1 on every boot before the      ║
    ║  application can even handle its first request.                     ║
    ║                                                                      ║
    ║  Vulnerable line (marked below):                                    ║
    ║    secret = os.environ['PAYMENT_SECRET_KEY']                        ║
    ╚══════════════════════════════════════════════════════════════════════╝
    """
    # ══ BUG LINE — raises KeyError if env var is not configured ══════════
    secret = os.environ['PAYMENT_SECRET_KEY']                   # <- FAULT 6
    # ════════════════════════════════════════════════════════════════════
    return secret


# ─────────────────────────────────────────────
# FAULT 7 — API_TIMEOUT_CASCADE
# Archetype: Cascading Third-Party API Outages
# ─────────────────────────────────────────────

def verify_with_payment_gateway(token: str) -> dict:
    """
    Calls an external payment gateway to verify a payment token.

    ╔══════════════════════════════════════════════════════════════════════╗
    ║  FAULT 7 — API_TIMEOUT_CASCADE                                      ║
    ║  Root Cause: requests.get() with no timeout keyword argument will   ║
    ║  wait indefinitely for the remote server to respond.                ║
    ║  When the gateway experiences an outage or high latency, every      ║
    ║  checkout thread stalls, worker slots fill up, and incoming         ║
    ║  requests queue behind them until the entire server becomes         ║
    ║  unresponsive — a cascading thread-starvation failure.              ║
    ║                                                                      ║
    ║  Vulnerable line (marked below):                                    ║
    ║    resp = requests.get(gateway_url)   <- no timeout arg!            ║
    ╚══════════════════════════════════════════════════════════════════════╝
    """
    gateway_url = f"https://httpbin.org/delay/30?token={token}"  # simulates slow gateway
    # ══ BUG LINE — no timeout; hangs the thread indefinitely ════════════
    resp = requests.get(gateway_url)               # <- FAULT 7
    # ════════════════════════════════════════════════════════════════════
    return {"status": "verified", "response": resp.status_code}


# ─────────────────────────────────────────────
# FAULT 8 — DB_DEADLOCK
# Archetype: Database Transaction Deadlocks
# ─────────────────────────────────────────────

def atomic_bundle_decrement(sku_a: str, sku_b: str, qty: int = 1) -> dict:
    """
    Decrements stock for two SKUs in a bundle purchase via two sequential INSERTs.

    ╔══════════════════════════════════════════════════════════════════════╗
    ║  FAULT 8 — DB_DEADLOCK                                              ║
    ║  Root Cause: Two concurrent bundle checkouts for (sku_A, sku_B)    ║
    ║  and (sku_B, sku_A) grab row-level write locks in opposite order:   ║
    ║    Tx1: LOCK sku_A --> wait for LOCK sku_B  (held by Tx2)          ║
    ║    Tx2: LOCK sku_B --> wait for LOCK sku_A  (held by Tx1)          ║
    ║  Both transactions stall permanently. No retry logic or canonical   ║
    ║  lock-ordering exists to break the cycle.                           ║
    ║                                                                      ║
    ║  Vulnerable line (marked below):                                    ║
    ║    conn.execute(INSERT ...)   <- no retry decorator on deadlock     ║
    ╚══════════════════════════════════════════════════════════════════════╝
    """
    with _db_connect() as conn:
        try:
            # ══ BUG — lock-acquisition order not standardised; no retry ══
            conn.execute(                                      # <- FAULT 8
                "INSERT INTO inventory_log (sku, qty_delta, order_id, logged_at) VALUES (?,?,?,?)",
                (sku_a, -qty, f"BUNDLE-{uuid.uuid4().hex[:6]}", datetime.now(timezone.utc).isoformat())
            )
            time.sleep(0.05)   # widens the concurrent lock window for demo
            conn.execute(
                "INSERT INTO inventory_log (sku, qty_delta, order_id, logged_at) VALUES (?,?,?,?)",
                (sku_b, -qty, f"BUNDLE-{uuid.uuid4().hex[:6]}", datetime.now(timezone.utc).isoformat())
            )
            # ════════════════════════════════════════════════════════════
            conn.commit()
            return {"status": "bundle_decremented", "sku_a": sku_a, "sku_b": sku_b}
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Bundle DB error: {exc}")


# ─────────────────────────────────────────────
# FAULT 9 — REDOS_CPU_SPIKE
# Archetype: Regular Expression Denial of Service (ReDoS)
# ─────────────────────────────────────────────

def validate_promo_input(promo_input: str) -> bool:
    """
    Validates that a promotional code contains only alphanumeric characters.

    ╔══════════════════════════════════════════════════════════════════════╗
    ║  FAULT 9 — REDOS_CPU_SPIKE                                          ║
    ║  Root Cause: The regex r'^([a-zA-Z0-9]+)+$' contains a nested      ║
    ║  quantifier (group+)+ which causes catastrophic backtracking on     ║
    ║  specifically crafted inputs ending in a non-matching character.    ║
    ║  A 28-char input 'AAAA...!' forces the regex engine into 2^28      ║
    ║  backtrack paths, pinning one CPU core at 100% for minutes.         ║
    ║                                                                      ║
    ║  Vulnerable line (marked below):                                    ║
    ║    pattern = re.compile(r'^([a-zA-Z0-9]+)+$')                      ║
    ╚══════════════════════════════════════════════════════════════════════╝
    """
    import re as _re
    # ══ BUG LINE — catastrophic backtracking regex pattern ═══════════════
    pattern = _re.compile(r'^([a-zA-Z0-9]+)+$')               # <- FAULT 9
    # ════════════════════════════════════════════════════════════════════
    # When __TRIGGER__ is passed, use the crafted ReDoS payload
    payload = ('A' * 16 + '!') if promo_input == '__TRIGGER__' else promo_input
    return bool(pattern.match(payload))


# ─────────────────────────────────────────────
# FAULT 10 — N_PLUS_1_QUERY
# Archetype: The N+1 Query Cascade
# ─────────────────────────────────────────────

def get_orders_with_lifetime_value() -> list:
    """
    Returns all orders enriched with the customer's total lifetime spending.

    ╔══════════════════════════════════════════════════════════════════════╗
    ║  FAULT 10 — N_PLUS_1_QUERY                                         ║
    ║  Root Cause: The function first fetches N order rows, then for each ║
    ║  row executes one additional SQL query to compute that customer's   ║
    ║  lifetime total. With N orders this generates N+1 round-trips to   ║
    ║  the database. At 1,000 orders: 1,001 SQL calls instead of 1       ║
    ║  optimised JOIN — causing severe latency and DB connection pool     ║
    ║  saturation under moderate load.                                    ║
    ║                                                                      ║
    ║  Vulnerable line (marked below):                                    ║
    ║    user_total = conn.execute(SELECT SUM ...) <- inside for-loop    ║
    ╚══════════════════════════════════════════════════════════════════════╝
    """
    with _db_connect() as conn:
        orders = conn.execute(
            "SELECT order_id, customer_name, email, payment_method, coupon_code, total_inr, created_at FROM orders"
        ).fetchall()
        enriched = []
        for order in orders:
            # ══ BUG LINE — 1 extra SQL query fired PER ORDER row (N+1) ══
            user_total = conn.execute(                         # <- FAULT 10
                "SELECT SUM(total_inr) FROM orders WHERE email=?",
                (order[2],)
            ).fetchone()[0]
            # ════════════════════════════════════════════════════════════
            enriched.append({
                "order_id":    order[0],
                "customer":    order[1],
                "email":       order[2],
                "payment":     order[3],
                "coupon":      order[4],
                "total_inr":   order[5],
                "created_at":  order[6],
                "lifetime_value": user_total or 0.0,
                "_query_note": "WARNING: 1 extra SQL query per row — classic N+1 pattern",
            })
        return enriched


# ─────────────────────────────────────────────
# Alert dispatcher -> HealOps Module 4 Gateway
# ─────────────────────────────────────────────

def dispatch_healops_alert(
    alert_type:    str,
    severity:      str,
    metric_name:   str,
    metric_value:  float,
    threshold:     float,
    logs:          str,
    details:       dict | None = None,
) -> None:
    """
    Fires a structured alert to the HealOps Gateway (Module 4).
    Mimics the same schema as target_app_2 so all downstream machinery
    (Module 2 AI Diagnostics, Streamlit dashboard, HTML portal) works
    identically with target_app_3.
    """
    payload = {
        "alert_id":       f"alt-{uuid.uuid4().hex[:8]}",
        "container_id":   f"target_app_3_{PORT}",
        "service_name":   SERVICE_NAME,
        "source_service": SERVICE_NAME,
        "alert_type":     alert_type,
        "severity":       severity,
        "metric_name":    metric_name,
        "metric_value":   metric_value,
        "threshold_value": threshold,
        "status":         "FIRING",
        "logs":           logs,
        "target_file":    os.path.abspath(__file__),
        "timestamp":      datetime.now(timezone.utc).isoformat(),
        "details":        details or {},
    }
    try:
        resp = requests.post(GATEWAY_URL, json=payload, timeout=5)
        logger.info(f"[HealOps Alert] {alert_type} dispatched → HTTP {resp.status_code}")
    except Exception as e:
        logger.warning(f"[HealOps Alert] Could not reach gateway: {e}")


# ─────────────────────────────────────────────
# FastAPI application
# ─────────────────────────────────────────────

async def _watch_self_reload(boot_digest: str) -> None:
    """Ensures Windows Uvicorn workers reload promptly when main.py changes on disk."""
    import asyncio
    import hashlib
    import signal

    file_path = os.path.abspath(__file__)
    while True:
        await asyncio.sleep(0.4)
        try:
            with open(file_path, "rb") as f:
                cur_digest = hashlib.sha256(f.read()).hexdigest()
            if cur_digest != boot_digest:
                await asyncio.sleep(0.6)
                logger.info(f"[SelfReload:{PORT}] Detected main.py digest change; exiting worker for clean reload.")
                signal.raise_signal(signal.SIGINT)
                await asyncio.sleep(2.5)
                os._exit(0)
        except asyncio.CancelledError:
            break
        except Exception:
            pass


@asynccontextmanager
async def lifespan(application: FastAPI):
    import asyncio
    import hashlib
    import shutil

    _init_db()
    # Save faulty code backup on FIRST boot (used by reset engine)
    if not os.path.exists(_FAULTY_BACKUP):
        shutil.copy2(__file__, _FAULTY_BACKUP)
        logger.info(f"[Reset Engine] Faulty code backup saved → {_FAULTY_BACKUP}")
    logger.info("═" * 60)
    logger.info(f"  ShopStream E-Commerce Storefront  |  port {PORT}")
    logger.info("  HealOps target_app_3  —  11 faults embedded")
    logger.info("  Reset backup: %s", _FAULTY_BACKUP)
    logger.info("═" * 60)

    reload_task = None
    if PORT in (8082, 8084) and os.environ.get("SHOPSTREAM_WATCH_RELOAD", "1") == "1":
        try:
            with open(os.path.abspath(__file__), "rb") as f:
                boot_digest = hashlib.sha256(f.read()).hexdigest()
            reload_task = asyncio.create_task(_watch_self_reload(boot_digest))
        except Exception as e:
            logger.debug(f"[SelfReload:{PORT}] Watcher init skipped: {e}")

    try:
        yield
    finally:
        if reload_task is not None:
            reload_task.cancel()
        logger.info("ShopStream shutting down.")


app = FastAPI(
    title="ShopStream E-Commerce API",
    version="3.0.0",
    description="Production-grade e-commerce backend for HealOps chaos engineering (target_app_3)",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────
# ═══ HTML STOREFRONT ═══
# Full Tailwind CSS + Vanilla JS single-page app
# ─────────────────────────────────────────────

STOREFRONT_HTML = r"""<!DOCTYPE html>
<html lang="en" class="h-full">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1.0"/>
  <title>ShopStream — Prime Electronics & Lifestyle Store</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.jsdelivr.net/npm/canvas-confetti@1.9.3/dist/confetti.browser.min.js"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=Plus+Jakarta+Sans:wght@600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap" rel="stylesheet"/>
  <style>
    :root {
      --amazon-dark: #131921;
      --amazon-nav: #232f3e;
      --amazon-yellow: #ffd814;
      --amazon-yellow-hover: #f7ca00;
      --amazon-orange: #ffa41c;
      --amazon-orange-hover: #fa8900;
      --flipkart-blue: #2874f0;
      --price-red: #B12704;
      --assured-blue: #007185;
    }
    * { font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }
    h1, h2, h3, .font-heading { font-family: 'Plus Jakarta Sans', sans-serif; }
    .font-mono { font-family: 'JetBrains Mono', monospace !important; font-variant-numeric: tabular-nums; }

    /* Custom Scrollbar */
    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: #f1f5f9; }
    ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 9999px; }
    ::-webkit-scrollbar-thumb:hover { background: #94a3b8; }

    /* Amazon/Flipkart Prime Badges */
    .badge-prime {
      background: linear-gradient(135deg, #00A8E1 0%, #007EB9 100%);
      color: #ffffff;
      font-weight: 800;
      font-style: italic;
      letter-spacing: -0.02em;
    }
    .badge-assured {
      background: linear-gradient(135deg, #2874F0 0%, #1754B5 100%);
      color: #ffffff;
      font-weight: 700;
    }

    /* Product Card Hover */
    .product-card {
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 0.75rem;
      transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
      position: relative;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .product-card:hover {
      border-color: #cbd5e1;
      box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.08), 0 8px 10px -6px rgba(0, 0, 0, 0.04);
      transform: translateY(-2px);
    }

    /* Amazon Style Buttons */
    .btn-amazon-cart {
      background: #ffd814;
      border: 1px solid #fcd200;
      border-radius: 9999px;
      color: #0f1111;
      font-weight: 600;
      font-size: 0.8125rem;
      padding: 0.5rem 1rem;
      transition: all 0.15s ease;
      cursor: pointer;
      box-shadow: 0 2px 5px rgba(213, 217, 217, 0.5);
    }
    .btn-amazon-cart:hover {
      background: #f7ca00;
      border-color: #f2c200;
      box-shadow: 0 2px 5px rgba(213, 217, 217, 0.8);
    }

    .btn-amazon-buy {
      background: #ffa41c;
      border: 1px solid #ff8f00;
      border-radius: 9999px;
      color: #0f1111;
      font-weight: 600;
      font-size: 0.8125rem;
      padding: 0.5rem 1rem;
      transition: all 0.15s ease;
      cursor: pointer;
    }
    .btn-amazon-buy:hover {
      background: #fa8900;
    }

    /* Animations */
    @keyframes pulseBeacon {
      0%, 100% { transform: scale(1); opacity: 1; }
      50% { transform: scale(1.15); opacity: 0.6; }
    }
    .pulse-beacon { animation: pulseBeacon 2s infinite ease-in-out; }

    .toast-anim {
      animation: slideInToast 0.3s cubic-bezier(0.16, 1, 0.3, 1);
    }
    @keyframes slideInToast {
      from { transform: translateY(20px); opacity: 0; }
      to { transform: translateY(0); opacity: 1; }
    }

    .drawer-backdrop {
      background: rgba(15, 23, 42, 0.6);
      backdrop-filter: blur(4px);
    }
  </style>
</head>
<body class="min-h-full bg-[#F8FAFC] text-slate-800 flex flex-col antialiased relative">

<!-- ═══════════════ MAIN E-COMMERCE NAVBAR (AMAZON / FLIPKART STYLE) ═══════════════ -->
<header class="bg-[#131921] text-white shadow-lg sticky top-0 z-40">
  <div class="max-w-[1440px] mx-auto px-4 py-2.5 flex items-center justify-between gap-4">
    <!-- Brand Logo -->
    <div class="flex items-center gap-6">
      <a href="/" class="flex items-center gap-1.5 focus:outline-none">
        <div class="w-8 h-8 rounded-lg bg-gradient-to-tr from-amber-400 to-amber-500 flex items-center justify-center font-black text-slate-950 text-lg shadow-sm">
          S
        </div>
        <div class="flex flex-col">
          <span class="text-xl font-black tracking-tight text-white leading-none">ShopStream<span class="text-amber-400">.</span></span>
          <span class="text-[9px] font-bold tracking-widest text-amber-400 uppercase font-mono">Prime Assured</span>
        </div>
      </a>

      <!-- Delivery Pin Location (Amazon Style) -->
      <div class="hidden lg:flex items-center gap-1.5 text-xs text-slate-300 hover:border hover:border-white/30 p-1.5 rounded cursor-pointer transition">
        <svg class="w-4 h-4 text-amber-400 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"/>
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"/>
        </svg>
        <div class="flex flex-col leading-tight">
          <span class="text-[10px] text-slate-400">Deliver to SRE Team</span>
          <span class="font-bold text-white">Bengaluru 560001</span>
        </div>
      </div>
    </div>

    <!-- Prominent Amazon Search Bar -->
    <div class="flex-1 max-w-2xl mx-2">
      <div class="flex rounded-lg overflow-hidden focus-within:ring-2 focus-within:ring-amber-400 shadow-sm">
        <select id="search-category" onchange="filterByCategory(this.value)" class="bg-[#e6e6e6] text-slate-800 text-xs px-3 py-2.5 font-medium border-r border-slate-300 focus:outline-none cursor-pointer hidden md:block">
          <option value="all">All Categories</option>
          <option value="Laptops">Laptops & PCs</option>
          <option value="Headphones">Headphones & Audio</option>
          <option value="Smartwatches">Wearables</option>
          <option value="Sneakers">Fashion & Kicks</option>
        </select>
        <div class="relative flex-1">
          <input
            id="search-input"
            type="text"
            oninput="filterProducts()"
            placeholder="Search Apple M3, Dell XPS, Sony WH-1000XM5, Jordan 1..."
            class="w-full bg-white text-slate-900 text-sm px-4 py-2.5 focus:outline-none"
          />
          <button id="search-clear-btn" onclick="clearSearch()" class="hidden absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 text-xs font-bold">
            ✕
          </button>
        </div>
        <button onclick="filterProducts()" class="bg-[#febd69] hover:bg-[#f3a847] text-slate-900 px-5 flex items-center justify-center transition cursor-pointer">
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/>
          </svg>
        </button>
      </div>
    </div>

    <!-- Right Header Actions -->
    <div class="flex items-center gap-5 text-xs">
      <!-- Currency Switcher -->
      <div class="hidden sm:flex items-center gap-1 font-bold text-white hover:text-amber-400 cursor-pointer">
        <span>🇮🇳 EN (₹)</span>
      </div>

      <!-- Account / Returns -->
      <div class="hidden md:flex flex-col leading-tight cursor-pointer">
        <span class="text-[10px] text-slate-400">Hello, DevOps Lead</span>
        <span class="font-bold text-white">Account & Lists ▾</span>
      </div>

      <!-- Orders -->
      <div class="hidden sm:flex flex-col leading-tight cursor-pointer" onclick="openAnalyticsDrawer()">
        <span class="text-[10px] text-slate-400">Returns</span>
        <span class="font-bold text-white">& Orders</span>
      </div>

      <!-- Chaos Triggers Popup Button -->
      <button onclick="openChaosModal()" class="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-400/10 hover:bg-amber-400/20 text-amber-300 border border-amber-400/30 text-xs font-bold transition cursor-pointer shadow-sm">
        <span class="w-2 h-2 rounded-full bg-amber-400 animate-pulse"></span>
        <span>⚡ Chaos Triggers</span>
      </button>

      <!-- Cart Button with Badge -->
      <button onclick="toggleCart()" class="flex items-center gap-2 relative bg-white/5 hover:bg-white/10 px-3 py-1.5 rounded-lg border border-white/10 transition cursor-pointer">
        <div class="relative">
          <svg class="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z"/>
          </svg>
          <span id="cart-badge" class="absolute -top-1.5 -right-2 w-5 h-5 rounded-full bg-[#f08804] text-slate-950 font-black text-xs flex items-center justify-center font-mono">
            0
          </span>
        </div>
        <div class="hidden sm:flex flex-col items-start leading-tight">
          <span class="text-[10px] text-slate-400">Cart Total</span>
          <span id="cart-header-subtotal" class="font-bold text-amber-400 font-mono">₹0</span>
        </div>
      </button>
    </div>
  </div>

  <!-- Secondary Category Navigation Bar (Amazon / Flipkart Sub-nav) -->
  <nav class="bg-[#232f3e] border-t border-slate-700/60 px-4 py-1.5 text-xs font-medium">
    <div class="max-w-[1440px] mx-auto flex items-center gap-6 overflow-x-auto whitespace-nowrap">
      <button onclick="filterByCategory('all')" class="flex items-center gap-1.5 text-white font-bold hover:text-amber-400 transition">
        <span>☰ All Departments</span>
      </button>
      <button onclick="filterByCategory('Laptops')" class="text-slate-300 hover:text-white transition">Laptops & Workstations</button>
      <button onclick="filterByCategory('Headphones')" class="text-slate-300 hover:text-white transition">Audio & ANC Headphones</button>
      <button onclick="filterByCategory('Smartwatches')" class="text-slate-300 hover:text-white transition">Wearables & Smartwatches</button>
      <button onclick="filterByCategory('Sneakers')" class="text-slate-300 hover:text-white transition">Sneakers & Apparel</button>
      <span class="text-slate-600">|</span>
      <span class="text-amber-400 font-bold flex items-center gap-1">
        <span>⚡ Lightning Deal: Flat 18% Off with code</span>
        <button onclick="copyPromo('SAVE50')" class="underline cursor-pointer">SAVE50</button>
      </span>
      <span class="text-slate-600">|</span>
      <a href="http://localhost:3001" target="_blank" class="text-indigo-300 hover:text-indigo-200 transition font-bold">
        ShopStream Cloud Portal (:3001) ↗
      </a>
    </div>
  </nav>
</header>

<!-- ═══════════════ HERO BANNER (AMAZON / FLIPKART STYLE FESTIVAL PROMO) ═══════════════ -->
<div class="bg-gradient-to-r from-[#1E293B] via-[#0F172A] to-[#1E1B4B] text-white border-b border-slate-700/50 py-8 px-4">
  <div class="max-w-[1440px] mx-auto flex flex-col md:flex-row items-center justify-between gap-6">
    <div class="space-y-3 max-w-xl text-center md:text-left">
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-amber-400/10 border border-amber-400/30 text-amber-300 text-xs font-bold font-mono uppercase tracking-wider">
        <span>⚡ Prime Electronics Festival · 24-Hr Flash Deals</span>
      </div>
      <h1 class="text-3xl sm:text-4xl font-extrabold tracking-tight text-white leading-tight">
        Next-Gen Pro Hardware & High-Fidelity Audio
      </h1>
      <p class="text-slate-300 text-sm leading-relaxed">
        Guaranteed Next-Day Express Delivery. Shop Apple M3 Max, Dell XPS 15 OLED, Sony ANC headphones, and Keychron keyboards with zero-cost EMI.
      </p>
      <div class="flex flex-wrap items-center justify-center md:justify-start gap-3 pt-1">
        <button onclick="filterByCategory('Laptops')" class="btn-amazon-cart text-xs px-4 py-2">
          Shop Laptops
        </button>
        <button onclick="filterByCategory('Headphones')" class="btn-amazon-buy text-xs px-4 py-2">
          Shop Headphones
        </button>
        <span class="text-xs text-slate-400 font-mono flex items-center gap-1 ml-2">
          🔒 256-Bit SSL Encrypted · 100% Genuine Pro Hardware · Free Express Prime Delivery
        </span>
      </div>
    </div>

    <!-- Quick Promo Code Highlight Box -->
    <div class="bg-white/5 border border-white/10 rounded-xl p-4 max-w-sm w-full space-y-2 backdrop-blur-sm shadow-xl">
      <div class="flex items-center justify-between text-xs">
        <span class="text-amber-400 font-bold uppercase tracking-wider">Today's Featured Coupon</span>
        <span class="text-[10px] font-mono bg-emerald-500/20 text-emerald-300 px-2 py-0.5 rounded border border-emerald-500/30">Active</span>
      </div>
      <div class="flex items-center justify-between p-2.5 rounded bg-slate-900 border border-white/10 font-mono text-xs">
        <span class="font-bold text-white text-sm">SAVE50</span>
        <button onclick="copyPromo('SAVE50')" class="text-amber-400 hover:text-amber-300 font-bold text-xs">
          Copy Code
        </button>
      </div>
      <p class="text-[11px] text-slate-400">
        Applies flat discount on cart checkout. <span class="text-amber-400">Test coupon code validation</span> to observe autonomous system resilience.
      </p>
    </div>
  </div>
</div>

<!-- ═══════════════ MAIN CONTENT AREA & PRODUCT CATALOG ═══════════════ -->
<main class="max-w-[1440px] mx-auto px-4 py-8 flex-1 w-full">
  <!-- Controls Bar: Category Pills + Search Stats -->
  <div class="flex flex-wrap items-center justify-between gap-4 mb-6 pb-4 border-b border-slate-200">
    <div class="flex items-center gap-2 overflow-x-auto pb-1">
      <button id="cat-all" onclick="filterByCategory('all')" class="px-3.5 py-1.5 rounded-full text-xs font-bold bg-slate-900 text-white shadow-sm transition">
        All Products
      </button>
      <button id="cat-Laptops" onclick="filterByCategory('Laptops')" class="px-3.5 py-1.5 rounded-full text-xs font-semibold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100 transition">
        Laptops
      </button>
      <button id="cat-Headphones" onclick="filterByCategory('Headphones')" class="px-3.5 py-1.5 rounded-full text-xs font-semibold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100 transition">
        Headphones
      </button>
      <button id="cat-Smartwatches" onclick="filterByCategory('Smartwatches')" class="px-3.5 py-1.5 rounded-full text-xs font-semibold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100 transition">
        Smartwatches
      </button>
      <button id="cat-Sneakers" onclick="filterByCategory('Sneakers')" class="px-3.5 py-1.5 rounded-full text-xs font-semibold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100 transition">
        Sneakers
      </button>
    </div>

    <div class="text-xs text-slate-500 font-mono">
      Showing <span id="product-count" class="font-bold text-slate-900">0</span> verified items · Prime Assured
    </div>
  </div>

  <!-- Real-time Incident Alert Box (Populates when 500 happens) -->
  <div id="incident-banner" class="hidden mb-6 p-4 rounded-xl bg-rose-50 border border-rose-300 text-rose-900 text-xs shadow-sm flex items-start gap-3">
    <span class="text-xl">⚠️</span>
    <div class="flex-1 space-y-1">
      <div class="font-bold text-sm text-rose-800 flex items-center justify-between">
        <span id="incident-title">Internal Server Error (HTTP 500) Intercepted</span>
        <span class="font-mono text-[10px] bg-rose-200 text-rose-900 px-2 py-0.5 rounded font-bold">Autonomous Telemetry Fired</span>
      </div>
      <p id="incident-desc" class="text-rose-700 leading-relaxed font-mono">
        TypeError: 'NoneType' object is not subscriptable at line 205 in main.py
      </p>
      <div class="pt-1 flex items-center gap-3">
        <span class="text-[11px] text-slate-600">Incident dispatched to Gateway :8000. Autonomous AST self-healing loop engaged.</span>
        <a href="http://localhost:3000" target="_blank" class="font-bold underline text-indigo-700 hover:text-indigo-900">
          View SRE Live Healing (:3000) →
        </a>
      </div>
    </div>
  </div>

  <!-- Product Catalog Grid -->
  <div id="products-grid" class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-5">
    <!-- Populated dynamically via renderProducts() -->
  </div>
</main>

<!-- ═══════════════ SLIDE-OVER CART DRAWER ═══════════════ -->
<div id="cart-drawer-backdrop" onclick="toggleCart()" class="hidden fixed inset-0 z-50 drawer-backdrop transition-opacity"></div>
<div id="cart-drawer" class="fixed top-0 right-0 bottom-0 z-50 w-full max-w-md bg-white shadow-2xl flex flex-col transform translate-x-full transition-transform duration-300 ease-in-out">
  <!-- Cart Header -->
  <div class="p-4 bg-[#131921] text-white flex items-center justify-between">
    <div class="flex items-center gap-2">
      <svg class="w-5 h-5 text-amber-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 11V7a4 4 0 00-8 0v4M5 9h14l1 12H4L5 9z"/>
      </svg>
      <h3 class="font-bold text-base text-white">Shopping Cart</h3>
      <span id="cart-items-count-tag" class="text-xs bg-amber-400 text-slate-950 font-bold px-2 py-0.5 rounded-full font-mono">0</span>
    </div>
    <button onclick="toggleCart()" class="w-8 h-8 rounded-lg bg-white/10 hover:bg-white/20 flex items-center justify-center text-white text-sm font-bold">
      ✕
    </button>
  </div>

  <!-- Free Delivery Progress Bar -->
  <div class="bg-amber-50 border-b border-amber-200 px-4 py-2.5 text-xs text-amber-900 flex items-center gap-2">
    <span>🚚</span>
    <span><strong>Your order qualifies for FREE Prime Next-Day Delivery!</strong></span>
  </div>

  <!-- Cart Items List -->
  <div id="cart-items-list" class="flex-1 overflow-y-auto p-4 divide-y divide-slate-100">
    <!-- Populated by renderCart() -->
  </div>

  <!-- Cart Footer / Checkout Summary -->
  <div class="p-4 bg-slate-50 border-t border-slate-200 space-y-3">
    <!-- Coupon Input -->
    <div class="space-y-1">
      <div class="flex gap-2">
        <input
          id="coupon-input"
          type="text"
          placeholder="Enter coupon (SAVE50 / FLASH100)"
          class="flex-1 px-3 py-2 text-xs font-mono border border-slate-300 rounded-lg focus:outline-none focus:ring-1 focus:ring-amber-500 uppercase"
        />
        <button onclick="applyCoupon()" class="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white font-bold text-xs rounded-lg transition">
          Apply
        </button>
      </div>
      <p id="coupon-feedback" class="text-[11px] font-mono hidden"></p>
    </div>

    <!-- Pricing Summary -->
    <div class="space-y-1.5 text-xs text-slate-600 font-mono">
      <div class="flex justify-between">
        <span>Items Subtotal:</span>
        <span id="cart-subtotal" class="font-bold text-slate-900">₹0</span>
      </div>
      <div id="cart-discount-row" class="hidden flex justify-between text-emerald-600">
        <span>Promotional Discount:</span>
        <span id="cart-discount">-₹0</span>
      </div>
      <div class="flex justify-between">
        <span>Estimated GST / Tax (18%):</span>
        <span id="cart-tax" class="text-slate-900">₹0</span>
      </div>
      <div class="flex justify-between">
        <span>Prime Delivery:</span>
        <span class="text-emerald-600 font-bold">FREE</span>
      </div>
      <div class="flex justify-between text-sm font-extrabold text-slate-900 pt-2 border-t border-slate-200">
        <span>Order Total:</span>
        <span id="cart-total" class="text-lg text-[#B12704]">₹0</span>
      </div>
    </div>

    <!-- Buy Button -->
    <button onclick="openCheckout()" class="w-full btn-amazon-buy py-3 text-sm flex items-center justify-center gap-2 font-bold shadow-md">
      <span>Proceed to Buy</span>
      <span id="checkout-btn-subtotal" class="font-mono"></span>
    </button>
  </div>
</div>

<!-- ═══════════════ PRODUCT DETAIL & SPECS MODAL (FAULT 11 TRIGGER) ═══════════════ -->
<div id="product-modal-backdrop" onclick="closeProductModal()" class="hidden fixed inset-0 z-50 drawer-backdrop"></div>
<div id="product-modal" class="hidden fixed top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-50 w-full max-w-2xl bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden flex flex-col max-h-[90vh]">
  <div class="p-4 bg-slate-900 text-white flex items-center justify-between">
    <div class="flex items-center gap-2">
      <span class="badge-prime px-2 py-0.5 rounded text-[10px]">PRIME</span>
      <h3 id="modal-product-name" class="font-bold text-sm text-white truncate max-w-md">Product Details</h3>
    </div>
    <button onclick="closeProductModal()" class="w-8 h-8 rounded-lg bg-white/10 hover:bg-white/20 flex items-center justify-center text-white text-sm font-bold">
      ✕
    </button>
  </div>

  <div id="modal-product-body" class="p-6 overflow-y-auto space-y-4">
    <!-- Populated by viewProduct(sku) -->
  </div>
</div>

<!-- ═══════════════ 1-CLICK CHECKOUT MODAL ═══════════════ -->
<div id="checkout-modal-backdrop" onclick="closeCheckout()" class="hidden fixed inset-0 z-50 drawer-backdrop"></div>
<div id="checkout-modal" class="hidden fixed top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-50 w-full max-w-lg bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden">
  <div class="p-4 bg-[#131921] text-white flex items-center justify-between">
    <h3 class="font-bold text-sm text-white">Review & Place Your Prime Order</h3>
    <button onclick="closeCheckout()" class="w-8 h-8 rounded-lg bg-white/10 hover:bg-white/20 flex items-center justify-center text-white text-sm font-bold">✕</button>
  </div>

  <form onsubmit="submitCheckout(event)" class="p-6 space-y-4 text-xs">
    <!-- Shipping Address -->
    <div class="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1">
      <span class="font-bold text-slate-900">Shipping to:</span>
      <p class="text-slate-600">DevOps & SRE Reliability Lab, Tech Park, Outer Ring Road, Bengaluru</p>
      <span class="text-emerald-600 font-bold">Guaranteed Delivery: Tomorrow by 11 AM</span>
    </div>

    <!-- Payment Option -->
    <div class="space-y-2">
      <span class="font-bold text-slate-900">Select Payment Method:</span>
      <div class="space-y-1.5 font-medium">
        <label class="flex items-center gap-2 p-2 rounded border border-slate-200 cursor-pointer hover:bg-slate-50">
          <input type="radio" name="payment" value="card" checked class="text-amber-500">
          <span>Credit / Debit Card (Visa / Mastercard ending in 4022)</span>
        </label>
        <label class="flex items-center gap-2 p-2 rounded border border-slate-200 cursor-pointer hover:bg-slate-50">
          <input type="radio" name="payment" value="upi" class="text-amber-500">
          <span>UPI Instant Payment (Google Pay / PhonePe)</span>
        </label>
      </div>
    </div>

    <!-- Error Banner inside checkout -->
    <div id="checkout-error" class="hidden p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-800 font-mono text-xs"></div>

    <div class="pt-2">
      <button type="submit" id="checkout-submit-btn" class="w-full btn-amazon-buy py-3 text-sm font-bold shadow-md">
        Place Your Order and Pay
      </button>
    </div>
  </form>
</div>


<!-- ═══════════════ CHAOS SIMULATION POPUP MODAL (ALL 11 TRIGGERS) ═══════════════ -->
<div id="chaos-modal-backdrop" onclick="closeChaosModal()" class="hidden fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-md transition-opacity duration-300"></div>

<div id="chaos-modal" class="hidden fixed top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-50 w-full max-w-4xl bg-[#0B0F17] text-white rounded-2xl shadow-2xl border border-slate-700/80 overflow-hidden flex flex-col max-h-[92vh] animate-in fade-in zoom-in-95 duration-200">
  <!-- Modal Header -->
  <div class="px-6 py-4 bg-gradient-to-r from-slate-900 via-indigo-950/40 to-slate-900 border-b border-slate-800 flex items-center justify-between">
    <div class="flex items-center gap-3">
      <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-amber-500 to-orange-500 flex items-center justify-center text-slate-950 font-black text-xl shadow-lg shadow-amber-500/20">
        ⚡
      </div>
      <div>
        <div class="flex items-center gap-2">
          <h2 class="text-base font-extrabold text-white tracking-tight">ShopStream Chaos Engineering Console</h2>
          <span class="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-amber-400/10 text-amber-300 border border-amber-400/30">11 Archetypes</span>
        </div>
        <p class="text-xs text-slate-400">Trigger controlled production faults to verify autonomous self-healing, failover & AST repair.</p>
      </div>
    </div>
    <button onclick="closeChaosModal()" class="w-8 h-8 rounded-lg bg-white/10 hover:bg-white/20 flex items-center justify-center text-white text-sm font-bold transition">
      ✕
    </button>
  </div>

  <!-- Filter Category Tabs -->
  <div class="px-6 py-2.5 bg-slate-900/60 border-b border-slate-800/80 flex items-center gap-2 overflow-x-auto text-xs font-mono">
    <button onclick="filterChaosCategory('all')" id="chaos-tab-all" class="px-3 py-1 rounded-lg bg-indigo-600 text-white font-bold transition">All Faults (11)</button>
    <button onclick="filterChaosCategory('crash')" id="chaos-tab-crash" class="px-3 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 transition">💥 Critical 500s (4)</button>
    <button onclick="filterChaosCategory('leak')" id="chaos-tab-leak" class="px-3 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 transition">🗄️ Leaks & DB (3)</button>
    <button onclick="filterChaosCategory('concurrency')" id="chaos-tab-concurrency" class="px-3 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 transition">⏱️ Concurrency & CPU (4)</button>
    <div class="ml-auto flex items-center gap-2">
      <span id="chaos-status-indicator" class="text-[11px] text-slate-400 font-mono hidden sm:inline">Ready to fire</span>
    </div>
  </div>

  <!-- Faults Grid -->
  <div class="p-5 overflow-y-auto max-h-[60vh] grid grid-cols-1 md:grid-cols-2 gap-3.5" id="chaos-cards-grid">

    <!-- Fault 1 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="crash">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-rose-500/20 text-rose-300 border border-rose-500/30">FAULT 1 · P1 CRITICAL</span>
          <span class="text-[10px] font-mono text-slate-400">ZeroDivisionError</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>🏷️ Coupon 100% Math Crash</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          Promo code <code class="text-amber-300 font-mono">FLASH100</code> registers discount factor 0. Division by zero in <code class="font-mono text-slate-300">calculate_discount()</code> crashes checkout.
        </p>
      </div>
      <button onclick="triggerFault('/cause-coupon-crash', 'Coupon ZeroDivision (FAULT 1)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-rose-600/20 hover:bg-rose-600 text-rose-200 hover:text-white font-bold text-xs border border-rose-500/30 hover:border-rose-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

    <!-- Fault 2 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="concurrency">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-amber-500/20 text-amber-300 border border-amber-500/30">FAULT 2 · P1 HIGH</span>
          <span class="text-[10px] font-mono text-slate-400">Race Condition</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>🔒 Inventory Race Condition</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          Concurrent checkout reads same stock without DB lock, overselling inventory below zero into negative quantities.
        </p>
      </div>
      <button onclick="triggerFault('/cause-fault-2', 'Inventory Race (FAULT 2)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-amber-600/20 hover:bg-amber-600 text-amber-200 hover:text-white font-bold text-xs border border-amber-500/30 hover:border-amber-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

    <!-- Fault 3 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="leak">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-purple-500/20 text-purple-300 border border-purple-500/30">FAULT 3 · P2 HIGH</span>
          <span class="text-[10px] font-mono text-slate-400">OOM Heap Leak</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>📈 Unbounded Session Heap Leak</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          Appends 4KB snapshots to global list without LRU eviction, continuously inflating heap until kernel OOM killer triggers.
        </p>
      </div>
      <button onclick="triggerFault('/cause-memory-leak', 'Session Leak (FAULT 3)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-purple-600/20 hover:bg-purple-600 text-purple-200 hover:text-white font-bold text-xs border border-purple-500/30 hover:border-purple-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

    <!-- Fault 4 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="crash">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-rose-500/20 text-rose-300 border border-rose-500/30">FAULT 4 · P1 CRITICAL</span>
          <span class="text-[10px] font-mono text-slate-400">KeyError / Schema</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>💳 Payment Schema KeyError</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          Direct bracket access <code class="font-mono text-amber-300">payment_data['payment_details']['token']</code> raises KeyError when CVV is omitted on mobile tokens.
        </p>
      </div>
      <button onclick="triggerFault('/cause-fault-4', 'Schema KeyError (FAULT 4)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-rose-600/20 hover:bg-rose-600 text-rose-200 hover:text-white font-bold text-xs border border-rose-500/30 hover:border-rose-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

    <!-- Fault 5 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="leak">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-purple-500/20 text-purple-300 border border-purple-500/30">FAULT 5 · P2 HIGH</span>
          <span class="text-[10px] font-mono text-slate-400">Connection Leak</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>🗄️ SQLite Connection Pool Leak</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          Opens raw <code class="font-mono text-slate-300">sqlite3.connect()</code> without context manager or <code class="font-mono text-slate-300">close()</code>, exhausting OS file descriptors.
        </p>
      </div>
      <button onclick="triggerFault('/cause-fault-5', 'DB Connection Leak (FAULT 5)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-purple-600/20 hover:bg-purple-600 text-purple-200 hover:text-white font-bold text-xs border border-purple-500/30 hover:border-purple-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

    <!-- Fault 6 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="crash">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-rose-500/20 text-rose-300 border border-rose-500/30">FAULT 6 · P1 CRITICAL</span>
          <span class="text-[10px] font-mono text-slate-400">Missing Env Var</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>📦 Missing Env Key Crash</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          Direct <code class="font-mono text-amber-300">os.environ['PAYMENT_SECRET_KEY']</code> crashes container on startup or VIP deals with CrashLoopBackOff.
        </p>
      </div>
      <button onclick="triggerFault('/cause-fault-6', 'Missing Env Var (FAULT 6)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-rose-600/20 hover:bg-rose-600 text-rose-200 hover:text-white font-bold text-xs border border-rose-500/30 hover:border-rose-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

    <!-- Fault 7 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="concurrency">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-amber-500/20 text-amber-300 border border-amber-500/30">FAULT 7 · P2 HIGH</span>
          <span class="text-[10px] font-mono text-slate-400">Thread Starvation</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>⏱️ API Timeout Thread Hang</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          External requests without <code class="font-mono text-slate-300">timeout=</code> freeze worker threads indefinitely when shipping gateway stalls.
        </p>
      </div>
      <button onclick="triggerFault('/cause-fault-7', 'API Timeout (FAULT 7)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-amber-600/20 hover:bg-amber-600 text-amber-200 hover:text-white font-bold text-xs border border-amber-500/30 hover:border-amber-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

    <!-- Fault 8 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="concurrency">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-amber-500/20 text-amber-300 border border-amber-500/30">FAULT 8 · P2 HIGH</span>
          <span class="text-[10px] font-mono text-slate-400">Database Deadlock</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>🛑 Database Deadlock Contention</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          Concurrent multi-table transactional writes executed in reverse lock order trigger mutual SQLite locks without backoff retry.
        </p>
      </div>
      <button onclick="triggerFault('/cause-fault-8', 'DB Deadlock (FAULT 8)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-amber-600/20 hover:bg-amber-600 text-amber-200 hover:text-white font-bold text-xs border border-amber-500/30 hover:border-amber-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

    <!-- Fault 9 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="concurrency">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-rose-500/20 text-rose-300 border border-rose-500/30">FAULT 9 · P1 CRITICAL</span>
          <span class="text-[10px] font-mono text-slate-400">100% CPU Spike</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>🧠 ReDoS Catastrophic Backtracking</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          Polynomial repeating regex evaluated on crafted promo code causes catastrophic backtracking, pinning all CPU cores at 100%.
        </p>
      </div>
      <button onclick="triggerFault('/cause-fault-9', 'ReDoS CPU Spike (FAULT 9)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-rose-600/20 hover:bg-rose-600 text-rose-200 hover:text-white font-bold text-xs border border-rose-500/30 hover:border-rose-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

    <!-- Fault 10 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="leak">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-blue-500/20 text-blue-300 border border-blue-500/30">FAULT 10 · P3 EFFICIENCY</span>
          <span class="text-[10px] font-mono text-slate-400">N+1 Query</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>🔄 N+1 SQL Query Cascade</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          Order analytics loop fires 50 individual SQL <code class="font-mono text-slate-300">SELECT SUM</code> queries instead of single indexed GROUP BY JOIN.
        </p>
      </div>
      <button onclick="triggerFault('/cause-fault-10', 'N+1 Query (FAULT 10)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-blue-600/20 hover:bg-blue-600 text-blue-200 hover:text-white font-bold text-xs border border-blue-500/30 hover:border-blue-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

    <!-- Fault 11 -->
    <div class="chaos-card bg-slate-900/80 hover:bg-slate-900 border border-slate-800 hover:border-slate-700 rounded-xl p-4 transition-all duration-200 flex flex-col justify-between" data-category="crash">
      <div class="space-y-2">
        <div class="flex items-center justify-between">
          <span class="px-2 py-0.5 rounded text-[10px] font-mono font-black bg-rose-500/20 text-rose-300 border border-rose-500/30">FAULT 11 · P1 CRITICAL</span>
          <span class="text-[10px] font-mono text-slate-400">NoneType Error</span>
        </div>
        <h4 class="text-xs font-bold text-white flex items-center gap-1.5">
          <span>💥 Product Specs NoneType Crash</span>
        </h4>
        <p class="text-[11px] text-slate-400 leading-relaxed">
          Dell XPS 15 OLED has <code class="font-mono text-amber-300">specs: None</code>. Direct indexing throws <code class="font-mono text-rose-400">TypeError: 'NoneType' object is not subscriptable</code>.
        </p>
      </div>
      <button onclick="triggerFault('/cause-product-crash', 'NoneType Specs (FAULT 11)')" class="mt-3.5 w-full py-2 px-3 rounded-lg bg-rose-600/20 hover:bg-rose-600 text-rose-200 hover:text-white font-bold text-xs border border-rose-500/30 hover:border-rose-500 transition flex items-center justify-center gap-2 cursor-pointer">
        <span>⚡ Fire Trigger</span>
      </button>
    </div>

  </div>

  <!-- Modal Footer -->
  <div class="px-6 py-4 bg-slate-950 border-t border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs">
    <div class="flex items-center gap-3">
      <button onclick="resetCodebase()" class="px-3.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-bold border border-slate-700 transition flex items-center gap-1.5 cursor-pointer">
        <span>🔄 Reset Codebase to Baseline</span>
      </button>
      <a href="http://localhost:3000" target="_blank" class="px-3.5 py-1.5 rounded-lg bg-indigo-600/20 hover:bg-indigo-600 text-indigo-300 hover:text-white font-bold border border-indigo-500/30 transition flex items-center gap-1.5">
        <span>📊 SRE Dashboard (:3000) ↗</span>
      </a>
    </div>
    <div id="chaos-modal-toast" class="text-emerald-400 font-mono text-[11px] font-bold"></div>
  </div>
</div>

<!-- ═══════════════ FLOATING CHAOS LAUNCHER ACTION BUTTON (FAB) ═══════════════ -->
<button id="chaos-fab" onclick="openChaosModal()" title="Open Chaos Engineering & Fault Simulator" class="fixed bottom-6 right-6 z-40 flex items-center gap-2.5 px-4 py-3 bg-gradient-to-r from-amber-500 via-orange-500 to-rose-500 text-slate-950 font-black rounded-full shadow-2xl hover:shadow-orange-500/50 hover:scale-105 active:scale-95 transition-all duration-200 border-2 border-white/30 backdrop-blur-md cursor-pointer group">
  <span class="relative flex h-3 w-3">
    <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-white opacity-80"></span>
    <span class="relative inline-flex rounded-full h-3 w-3 bg-white"></span>
  </span>
  <span class="text-xs uppercase tracking-wider font-extrabold text-slate-950">⚡ Simulate Faults</span>
  <span class="text-[10px] bg-slate-950/20 px-1.5 py-0.5 rounded-full font-mono">11</span>
</button>

<!-- ═══════════════ TOAST CONTAINER ═══════════════ -->
<div id="toast-container" class="fixed bottom-6 right-6 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none"></div>

<!-- ═══════════════ JAVASCRIPT LOGIC ═══════════════ -->
<script>
"use strict";

let allProducts = [];
let cart = {};           // sku → {product, quantity}
let appliedCoupon = null;
let appliedDiscount = 0;
let activeCategory = 'all';
let searchQuery = '';

const INR = n => '₹' + Number(n).toLocaleString('en-IN', {minimumFractionDigits: 0, maximumFractionDigits: 0});
const TAX_RATE = 0.18;

document.addEventListener('DOMContentLoaded', () => {
  fetchProducts();
  renderCart();
});

/* ─── TOAST NOTIFICATIONS ─── */
function showToast(msg, type='info', details='') {
  const container = document.getElementById('toast-container');
  const colours = {
    success: 'bg-emerald-700 border-emerald-500 text-white',
    error: 'bg-rose-700 border-rose-500 text-white',
    warn: 'bg-amber-600 border-amber-500 text-white',
    info: 'bg-slate-900 border-slate-700 text-white',
  };
  const icons = { success: '✓', error: '✕', warn: '⚠️', info: 'ℹ' };
  
  const el = document.createElement('div');
  el.className = `toast-anim flex flex-col gap-1 p-3.5 rounded-xl border shadow-xl ${colours[type] || colours.info} pointer-events-auto text-xs font-sans`;
  el.innerHTML = `
    <div class="flex items-center gap-2 font-bold">
      <span>${icons[type] || '•'}</span>
      <span>${msg}</span>
    </div>
    ${details ? `<div class="text-[11px] opacity-90 font-mono pl-4">${details}</div>` : ''}
  `;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transition = 'opacity 0.3s';
    setTimeout(() => el.remove(), 300);
  }, 4200);
}

/* ─── FETCH & RENDER PRODUCTS ─── */
async function fetchProducts() {
  try {
    const res = await fetch('/api/products');
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    allProducts = await res.json();
    applyFilters();
  } catch(e) {
    showToast('Failed to load catalog', 'error', e.message);
  }
}

function renderProducts(products) {
  const grid = document.getElementById('products-grid');
  document.getElementById('product-count').textContent = products.length;

  if (products.length === 0) {
    grid.innerHTML = `
      <div class="col-span-full py-16 text-center text-slate-400 space-y-2">
        <p class="text-base font-bold text-slate-700">No matching products found</p>
        <p class="text-xs">Try adjusting your search query or category filters.</p>
        <button onclick="clearSearch()" class="mt-2 px-4 py-1.5 rounded bg-slate-900 text-white text-xs font-bold">Clear Filters</button>
      </div>`;
    return;
  }

  grid.innerHTML = products.map(p => {
    const discountPct = Math.round(12 + (p.price_inr % 15));
    const originalPrice = Math.round(p.price_inr * (1 + discountPct/100));
    const inStock = p.stock > 0;

    return `
      <div class="product-card p-4 space-y-3">
        <div>
          <!-- Product Image Container -->
          <div class="relative w-full aspect-square bg-slate-100 rounded-lg overflow-hidden flex items-center justify-center p-3 mb-3">
            <img src="${p.image}" alt="${p.name}" class="w-full h-full object-contain mix-blend-multiply transition-transform duration-300 hover:scale-105" loading="lazy" />
            <span class="badge-prime absolute top-2 left-2 px-2 py-0.5 rounded text-[9px]">PRIME</span>
            ${p.badge ? `<span class="badge-assured absolute top-2 right-2 px-2 py-0.5 rounded text-[9px]">${p.badge}</span>` : ''}
          </div>

          <!-- Brand & Category -->
          <div class="flex items-center justify-between text-[11px] text-slate-400 font-mono">
            <span class="font-bold text-slate-500 uppercase">${p.brand}</span>
            <span>${p.category}</span>
          </div>

          <!-- Product Title -->
          <h3 class="font-bold text-sm text-slate-900 hover:text-amber-600 cursor-pointer line-clamp-2 leading-snug mt-1" onclick="viewProduct('${p.sku}')" title="${p.name}">
            ${p.name}
          </h3>

          <!-- Star Ratings -->
          <div class="flex items-center gap-1.5 text-xs mt-1.5">
            <span class="text-amber-500 font-bold">★ ${p.rating}</span>
            <span class="text-slate-400 text-[11px]">(${p.review_count ? p.review_count.toLocaleString() : '1,240'})</span>
          </div>

          <!-- Price Display (Amazon / Flipkart Style) -->
          <div class="mt-2 space-y-0.5">
            <div class="flex items-baseline gap-2">
              <span class="text-lg font-black text-slate-950 font-mono">${INR(p.price_inr)}</span>
              <span class="text-xs text-slate-400 line-through font-mono">${INR(originalPrice)}</span>
              <span class="text-[11px] font-bold text-emerald-600 font-mono">${discountPct}% off</span>
            </div>
            <div class="text-[11px] text-emerald-700 font-medium">FREE One-Day Delivery by Tomorrow 11 AM</div>
          </div>

          <!-- Specs Preview snippet -->
          ${p.specs_summary ? `<p class="text-[11px] text-slate-500 line-clamp-1 mt-1 font-mono">${p.specs_summary}</p>` : ''}
        </div>

        <!-- Action Buttons -->
        <div class="pt-3 border-t border-slate-100 flex flex-col gap-2">
          <button onclick="addToCart('${p.sku}')" class="w-full btn-amazon-cart text-xs py-2 flex items-center justify-center gap-1.5 shadow-sm">
            <span>Add to Cart</span>
          </button>
          <button onclick="viewProduct('${p.sku}')" class="w-full py-1.5 text-xs text-slate-600 hover:text-slate-900 font-semibold bg-slate-50 hover:bg-slate-100 rounded-full border border-slate-200 transition">
            View Full Specs ↗
          </button>
        </div>
      </div>
    `;
  }).join('');
}

/* ─── FILTERS & SEARCH ─── */
function filterProducts() {
  searchQuery = document.getElementById('search-input').value.toLowerCase().trim();
  document.getElementById('search-clear-btn').classList.toggle('hidden', !searchQuery);
  applyFilters();
}

function clearSearch() {
  document.getElementById('search-input').value = '';
  document.getElementById('search-clear-btn').classList.add('hidden');
  searchQuery = '';
  applyFilters();
}

function filterByCategory(cat) {
  activeCategory = cat;
  const select = document.getElementById('search-category');
  if (select) select.value = cat;

  ['all', 'Laptops', 'Headphones', 'Smartwatches', 'Sneakers'].forEach(c => {
    const btn = document.getElementById(`cat-${c}`);
    if (btn) {
      if (c === cat) {
        btn.className = 'px-3.5 py-1.5 rounded-full text-xs font-bold bg-slate-900 text-white shadow-sm transition';
      } else {
        btn.className = 'px-3.5 py-1.5 rounded-full text-xs font-semibold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100 transition';
      }
    }
  });

  applyFilters();
}

function applyFilters() {
  let list = allProducts;
  if (activeCategory !== 'all') {
    list = list.filter(p => p.category.toLowerCase() === activeCategory.toLowerCase());
  }
  if (searchQuery) {
    list = list.filter(p =>
      p.name.toLowerCase().includes(searchQuery) ||
      p.brand.toLowerCase().includes(searchQuery) ||
      (p.specs_summary && p.specs_summary.toLowerCase().includes(searchQuery))
    );
  }
  renderProducts(list);
}

/* ─── CART ACTIONS ─── */
function addToCart(sku) {
  const product = allProducts.find(p => p.sku === sku);
  if (!product) return;
  if (cart[sku]) {
    cart[sku].quantity++;
  } else {
    cart[sku] = { product, quantity: 1 };
  }
  renderCart();
  showToast(`${product.name.split(' ').slice(0, 3).join(' ')} added to cart`, 'success');
}

function updateQty(sku, delta) {
  if (!cart[sku]) return;
  cart[sku].quantity += delta;
  if (cart[sku].quantity <= 0) {
    delete cart[sku];
  }
  renderCart();
}

function getCartTotals() {
  const items = Object.values(cart);
  const count = items.reduce((sum, item) => sum + item.quantity, 0);
  const subtotal = items.reduce((sum, item) => sum + item.product.price_inr * item.quantity, 0);
  const discount = Math.min(appliedDiscount, subtotal);
  const tax = Math.round((subtotal - discount) * TAX_RATE);
  const total = Math.max(0, subtotal - discount + tax);
  return { count, subtotal, discount, tax, total };
}

function renderCart() {
  const { count, subtotal, discount, tax, total } = getCartTotals();

  // Header & Drawer badges
  document.getElementById('cart-badge').textContent = count;
  document.getElementById('cart-items-count-tag').textContent = count;
  document.getElementById('cart-header-subtotal').textContent = INR(subtotal);

  // Summary fields
  document.getElementById('cart-subtotal').textContent = INR(subtotal);
  document.getElementById('cart-tax').textContent = INR(tax);
  document.getElementById('cart-total').textContent = INR(total);
  document.getElementById('checkout-btn-subtotal').textContent = `(${count} items · ${INR(total)})`;

  const discountRow = document.getElementById('cart-discount-row');
  if (discount > 0) {
    discountRow.classList.remove('hidden');
    document.getElementById('cart-discount').textContent = `-${INR(discount)}`;
  } else {
    discountRow.classList.add('hidden');
  }

  // Items container
  const container = document.getElementById('cart-items-list');
  const items = Object.values(cart);

  if (items.length === 0) {
    container.innerHTML = `
      <div class="py-16 text-center text-slate-400 space-y-2">
        <p class="text-sm font-bold text-slate-700">Your Amazon cart is empty</p>
        <p class="text-xs">Explore best-sellers and lightning deals today!</p>
      </div>`;
    return;
  }

  container.innerHTML = items.map(({ product: p, quantity }) => `
    <div class="py-3 flex gap-3 text-xs">
      <img src="${p.image}" alt="${p.name}" class="w-16 h-16 object-contain bg-slate-50 p-1 rounded border border-slate-200 shrink-0"/>
      <div class="flex-1 space-y-1">
        <div class="font-bold text-slate-900 line-clamp-1">${p.name}</div>
        <div class="text-slate-500 font-mono">${INR(p.price_inr)} each</div>
        <div class="flex items-center gap-3 pt-1">
          <div class="flex items-center border border-slate-300 rounded font-mono font-bold">
            <button onclick="updateQty('${p.sku}', -1)" class="px-2 py-0.5 hover:bg-slate-100">-</button>
            <span class="px-2">${quantity}</span>
            <button onclick="updateQty('${p.sku}', 1)" class="px-2 py-0.5 hover:bg-slate-100">+</button>
          </div>
          <button onclick="updateQty('${p.sku}', -${quantity})" class="text-slate-400 hover:text-rose-600 text-xs">
            Delete
          </button>
        </div>
      </div>
      <div class="font-bold text-slate-900 font-mono text-sm">
        ${INR(p.price_inr * quantity)}
      </div>
    </div>
  `).join('');
}

function toggleCart() {
  const drawer = document.getElementById('cart-drawer');
  const backdrop = document.getElementById('cart-drawer-backdrop');
  const isOpen = !drawer.classList.contains('translate-x-full');

  if (isOpen) {
    drawer.classList.add('translate-x-full');
    backdrop.classList.add('hidden');
  } else {
    drawer.classList.remove('translate-x-full');
    backdrop.classList.remove('hidden');
  }
}

function copyPromo(code) {
  navigator.clipboard.writeText(code).then(() => {
    showToast(`Coupon ${code} copied to clipboard!`, 'info');
    const input = document.getElementById('coupon-input');
    if (input) input.value = code;
  });
}

/* ─── COUPON APPLICATION (FAULT 1 ZERO DIVISION TRIGGER) ─── */
async function applyCoupon() {
  const input = document.getElementById('coupon-input');
  const code = (input.value || '').trim();
  const feedback = document.getElementById('coupon-feedback');
  feedback.classList.remove('hidden');

  if (!code) {
    feedback.textContent = 'Please enter a coupon code';
    feedback.className = 'text-[11px] font-mono text-amber-600';
    return;
  }

  const { subtotal } = getCartTotals();
  if (subtotal === 0) {
    feedback.textContent = 'Add items to cart before applying coupon';
    feedback.className = 'text-[11px] font-mono text-amber-600';
    return;
  }

  try {
    const res = await fetch(`/api/coupon/validate?code=${encodeURIComponent(code)}&cart_total=${subtotal}`);
    const data = await res.json();

    if (!res.ok) {
      // FAULT 1 TRIGGERED: ZeroDivisionError
      feedback.textContent = `HTTP ${res.status}: ${data.detail || 'ZeroDivisionError in coupon calculation'}`;
      feedback.className = 'text-[11px] font-mono text-rose-600 font-bold';

      // Show Incident Banner on Storefront
      document.getElementById('incident-banner').classList.remove('hidden');
      document.getElementById('incident-title').textContent = `HTTP 500: ZeroDivisionError in Coupon ${code}`;
      document.getElementById('incident-desc').textContent = data.detail || 'ZeroDivisionError: division by zero in calculate_coupon_discount()';

      showToast('HTTP 500: Coupon ZeroDivision Crash', 'error', 'Incident dispatched to HealOps Autonomous Gateway');
      return;
    }

    appliedCoupon = code;
    appliedDiscount = data.discount_amount || Math.round(subtotal * 0.15);
    feedback.textContent = `✓ Coupon ${code} applied: Saved ${INR(appliedDiscount)}`;
    feedback.className = 'text-[11px] font-mono text-emerald-600 font-bold';
    renderCart();
    showToast(`Coupon ${code} applied successfully!`, 'success');
  } catch(e) {
    feedback.textContent = `Error: ${e.message}`;
    feedback.className = 'text-[11px] font-mono text-rose-600';
  }
}

/* ─── PRODUCT DETAIL & SPECS (FAULT 11 NONETYPE TRIGGER) ─── */
async function viewProduct(sku) {
  const modal = document.getElementById('product-modal');
  const backdrop = document.getElementById('product-modal-backdrop');
  const body = document.getElementById('modal-product-body');
  const title = document.getElementById('modal-product-name');

  modal.classList.remove('hidden');
  backdrop.classList.remove('hidden');
  title.textContent = 'Loading Product Specifications...';
  body.innerHTML = `
    <div class="py-12 text-center text-slate-400 font-mono text-xs">
      Querying target_app_3 database & specs catalog...
    </div>`;

  try {
    const res = await fetch(`/api/products/${sku}`);
    const data = await res.json();

    if (!res.ok) {
      // FAULT 11 TRIGGERED: NoneType TypeError
      title.textContent = `Server Error 500 — ${sku}`;
      body.innerHTML = `
        <div class="p-4 rounded-xl bg-rose-50 border border-rose-300 space-y-3">
          <div class="flex items-center gap-2 text-rose-800 font-bold text-sm">
            <span>💥 Exception Thrown: TypeError</span>
            <span class="text-xs bg-rose-200 text-rose-900 px-2 py-0.5 rounded font-mono">FAULT 11</span>
          </div>
          <p class="font-mono text-xs text-rose-700 bg-white p-3 rounded border border-rose-200">
            ${data.detail || "TypeError: 'NoneType' object is not subscriptable (in viewProductSpecs on product['specs'])"}
          </p>
          <div class="text-xs text-slate-700 space-y-1">
            <p><strong>HealOps Autonomous Telemetry:</strong> An automated alert has been dispatched to Gateway <code class="bg-slate-100 px-1 py-0.5 rounded font-mono">:8000</code>.</p>
            <p>RAG Diagnostic Engine is synthesizing AST mutation to patch <code class="bg-slate-100 px-1 py-0.5 rounded font-mono">target_app_3/main.py</code>.</p>
          </div>
          <div class="pt-2 flex gap-3">
            <a href="http://localhost:3000" target="_blank" class="px-4 py-2 rounded-lg bg-indigo-600 text-white font-bold text-xs hover:bg-indigo-500 transition">
              Open SRE Command Center (:3000) →
            </a>
            <button onclick="closeProductModal()" class="px-4 py-2 rounded-lg bg-slate-200 text-slate-800 font-bold text-xs hover:bg-slate-300">
              Dismiss
            </button>
          </div>
        </div>
      `;

      // Trigger main page incident banner
      document.getElementById('incident-banner').classList.remove('hidden');
      document.getElementById('incident-title').textContent = `HTTP 500: Product Specs Crash on ${sku}`;
      document.getElementById('incident-desc').textContent = data.detail || "TypeError: 'NoneType' object is not subscriptable in product['specs']";

      showToast('HTTP 500: NoneType Crash Intercepted', 'error', 'Incident logged to HealOps');
      return;
    }

    // Success Specs View
    title.textContent = data.name;
    const p = data;
    body.innerHTML = `
      <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div class="bg-slate-50 p-4 rounded-xl flex items-center justify-center">
          <img src="${p.image}" alt="${p.name}" class="max-h-60 object-contain mix-blend-multiply"/>
        </div>
        <div class="space-y-3 text-xs">
          <span class="badge-prime px-2 py-0.5 rounded text-[10px]">AMAZON PRIME</span>
          <h2 class="font-bold text-base text-slate-900">${p.name}</h2>
          <div class="text-xl font-black text-slate-950 font-mono">${INR(p.price_inr)}</div>
          <p class="text-slate-600">${p.specs_summary || ''}</p>
          
          <div class="border-t border-slate-200 pt-3 space-y-2 font-mono">
            <div class="font-bold text-slate-900 font-sans text-xs">Technical Specifications:</div>
            ${p.specs ? `
              <table class="w-full text-left text-xs">
                ${Object.entries(p.specs).map(([k, v]) => `
                  <tr class="border-b border-slate-100">
                    <td class="py-1 text-slate-400 capitalize">${k}</td>
                    <td class="py-1 text-slate-800 font-semibold">${typeof v === 'object' ? JSON.stringify(v) : v}</td>
                  </tr>
                `).join('')}
              </table>
            ` : '<p class="text-emerald-600 font-sans">AST patch active: Specs safely guarded.</p>'}
          </div>

          <div class="pt-3 flex gap-2">
            <button onclick="addToCart('${p.sku}'); closeProductModal();" class="flex-1 btn-amazon-cart py-2.5">
              Add to Cart
            </button>
          </div>
        </div>
      </div>
    `;
  } catch(e) {
    body.innerHTML = `<div class="text-rose-600 font-mono text-xs">Fetch failed: ${e.message}</div>`;
  }
}

function closeProductModal() {
  document.getElementById('product-modal').classList.add('hidden');
  document.getElementById('product-modal-backdrop').classList.add('hidden');
}

/* ─── CHECKOUT MODAL FLOW ─── */
function openCheckout() {
  const { count } = getCartTotals();
  if (count === 0) {
    showToast('Your cart is empty', 'warn');
    return;
  }
  toggleCart();
  document.getElementById('checkout-modal').classList.remove('hidden');
  document.getElementById('checkout-modal-backdrop').classList.remove('hidden');
}

function closeCheckout() {
  document.getElementById('checkout-modal').classList.add('hidden');
  document.getElementById('checkout-modal-backdrop').classList.add('hidden');
}

async function submitCheckout(e) {
  e.preventDefault();
  const btn = document.getElementById('checkout-submit-btn');
  const errBox = document.getElementById('checkout-error');
  if (errBox) errBox.classList.add('hidden');
  btn.disabled = true;
  btn.textContent = 'Processing Order with Bank...';

  const selectedRadio = document.querySelector('input[name="payment"]:checked');
  const paymentMethod = selectedRadio && selectedRadio.value === 'upi' ? 'UPI' : 'CARD';
  const payloadBody = {
    customer_name: 'SRE Reliability Engineer',
    email: 'sre@healops.io',
    cart_items: Object.keys(cart).map(k => ({
      sku: k,
      quantity: cart[k].quantity,
      name: cart[k].product?.name || '',
      price_inr: cart[k].product?.price_inr || 0,
    })),
    coupon_code: appliedCoupon || null,
    payment_method: paymentMethod,
    payment_payload: paymentMethod === 'CARD'
      ? { payment_details: { token: 'tok_visa_4022', cvv: '424', expiry: '12/28' } }
      : null,
  };

  try {
    const res = await fetch('/api/orders/checkout', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payloadBody),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      if (errBox) {
        errBox.classList.remove('hidden');
        errBox.textContent = `Checkout Failed: ${typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail || 'Server Fault')}`;
      }
      btn.disabled = false;
      btn.textContent = 'Place Your Order and Pay';
      return;
    }

    closeCheckout();
    cart = {};
    appliedCoupon = null;
    appliedDiscount = 0;
    renderCart();
    fetchProducts();
    btn.disabled = false;
    btn.textContent = 'Place Your Order and Pay';
    showToast('🎉 Order Placed Successfully! Prime Delivery in progress.', 'success');
    if (typeof confetti === 'function') {
      confetti({ particleCount: 90, spread: 70, origin: { y: 0.6 } });
    }
  } catch(err) {
    showToast('Checkout network error', 'error', err.message);
    btn.disabled = false;
    btn.textContent = 'Place Your Order and Pay';
  }
}


/* ─── CHAOS SIMULATION POPUP MODAL HANDLERS ─── */
function openChaosModal() {
  const modal = document.getElementById('chaos-modal');
  const backdrop = document.getElementById('chaos-modal-backdrop');
  if (modal && backdrop) {
    modal.classList.remove('hidden');
    backdrop.classList.remove('hidden');
  }
}

function closeChaosModal() {
  const modal = document.getElementById('chaos-modal');
  const backdrop = document.getElementById('chaos-modal-backdrop');
  if (modal && backdrop) {
    modal.classList.add('hidden');
    backdrop.classList.add('hidden');
  }
}

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    closeChaosModal();
    closeProductModal();
    closeCheckout();
  }
});

function filterChaosCategory(cat) {
  const tabs = ['all', 'crash', 'leak', 'concurrency'];
  tabs.forEach(t => {
    const el = document.getElementById(`chaos-tab-${t}`);
    if (el) {
      if (t === cat) {
        el.className = 'px-3 py-1 rounded-lg bg-indigo-600 text-white font-bold transition';
      } else {
        el.className = 'px-3 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 transition';
      }
    }
  });

  const cards = document.querySelectorAll('.chaos-card');
  cards.forEach(card => {
    if (cat === 'all' || card.getAttribute('data-category') === cat) {
      card.style.display = 'flex';
    } else {
      card.style.display = 'none';
    }
  });
}

async function triggerFault(endpoint, name) {
  const indicator = document.getElementById('chaos-status-indicator');
  const modalToast = document.getElementById('chaos-modal-toast');
  if (indicator) indicator.textContent = `Firing ${name}...`;
  if (modalToast) modalToast.textContent = `Dispatched ${name} to cluster...`;

  showToast(`⚡ Fired ${name}`, 'warn', 'Dispatched to cluster gateway');

  try {
    const res = await fetch(endpoint, { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      showToast(`✓ ${name} processed by cluster`, 'success', data.detail || 'Telemetry alert transmitted');
      if (modalToast) modalToast.textContent = `✓ ${name} triggered (HTTP ${res.status})`;
    } else {
      showToast(`💥 ${name} produced expected fault`, 'error', data.detail || `HTTP ${res.status}`);
      if (modalToast) modalToast.textContent = `💥 Fault observed: HTTP ${res.status}`;
    }
  } catch (err) {
    showToast(`Dispatched ${name}`, 'info', err.message);
    if (modalToast) modalToast.textContent = `Alert transmitted to cluster gateway`;
  } finally {
    if (indicator) {
      setTimeout(() => { indicator.textContent = 'Ready to fire'; }, 3000);
    }
  }
}

/* ─── SRE CHAOS SHORTCUTS ─── */
async function triggerProductCrash() {
  viewProduct('LT-DELL-XPS15');
}

async function triggerCouponCrashBar() {
  if (Object.keys(cart).length === 0) {
    addToCart('LT-DELL-XPS15');
  }
  toggleCart();
  const input = document.getElementById('coupon-input');
  if (input) input.value = 'FLASH100';
  await applyCoupon();
}

async function triggerCardCrashBar() {
  openCheckout();
  document.getElementById('checkout-submit-btn').click();
}

async function openAnalyticsDrawer() {
  showToast('Triggering Database Connection Pool Leak...', 'warn');
  try {
    await fetch('/api/orders/analytics');
    showToast('DB Leak query executed on SQLite handle pool', 'info');
  } catch(e) {}
}

async function openVipDeals() {
  showToast('Querying VIP Deals (Missing Env Var)...', 'warn');
  try {
    const res = await fetch('/api/deals/vip');
    if (!res.ok) {
      const d = await res.json();
      showToast('HTTP 500: Missing VIP_SECRET_KEY', 'error', d.detail);
    }
  } catch(e) {}
}

async function resetCodebase() {
  showToast('Resetting codebase to baseline faulty state...', 'info');
  try {
    const res = await fetch('/api/reset-codebase', { method: 'POST' });
    if (res.ok) {
      showToast('Target codebase successfully restored!', 'success');
      setTimeout(() => location.reload(), 1000);
    }
  } catch(e) {
    showToast('Reset request dispatched', 'info');
  }
}
</script>
</body>
</html>
"""


# ─────────────────────────────────────────────

# ─────────────────────────────────────────────
# Node Drain / Maintenance Mode Simulation
# ─────────────────────────────────────────────
IS_DRAINED = False

DRAINED_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Node A Quarantined — HealOps Traffic Failover Active</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=Plus+Jakarta+Sans:wght@400;600;800&display=swap" rel="stylesheet"/>
</head>
<body class="bg-slate-950 text-slate-100 min-h-screen flex items-center justify-center p-6 font-['Plus_Jakarta_Sans']">
  <div class="max-w-xl w-full bg-slate-900/90 border border-rose-500/40 rounded-2xl p-8 shadow-2xl backdrop-blur-xl relative overflow-hidden text-center">
    <div class="absolute -top-24 -right-24 w-48 h-48 bg-rose-500/10 rounded-full blur-3xl pointer-events-none"></div>
    <div class="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-rose-500/15 border border-rose-500/40 text-rose-400 font-mono text-xs font-bold mb-6 animate-pulse">
      <span class="w-2 h-2 rounded-full bg-rose-500 animate-ping"></span>
      STATUS: DRAINED / QUARANTINED (NODE A)
    </div>
    
    <h1 class="text-2xl font-extrabold text-white mb-3">Primary Node A (:8082) Is Offline</h1>
    <p class="text-slate-400 text-sm leading-relaxed mb-6">
      This upstream microservice instance was <strong class="text-rose-300">manually drained by an SRE operator</strong> or quarantined due to an isolated container fault. Direct traffic to port <code class="text-rose-400 font-mono font-bold">:8082</code> is currently suspended.
    </p>

    <div class="p-4 rounded-xl bg-slate-950/80 border border-slate-800 text-left space-y-2 mb-6 font-mono text-xs">
      <div class="flex items-center justify-between text-slate-400">
        <span>Load Balancer (:8080):</span>
        <span class="text-emerald-400 font-bold">● ACTIVE FAILOVER</span>
      </div>
      <div class="flex items-center justify-between text-slate-400">
        <span>Active Serving Node:</span>
        <span class="text-cyan-400 font-bold">Node B Replica (:8084)</span>
      </div>
      <div class="flex items-center justify-between text-slate-400">
        <span>Customer Downtime:</span>
        <span class="text-emerald-400 font-bold">0.00 ms (Zero Dropped Packets)</span>
      </div>
    </div>

    <div class="flex flex-col sm:flex-row items-center justify-center gap-3">
      <a href="http://localhost:8080" class="w-full sm:w-auto px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-bold text-xs shadow-lg shadow-indigo-600/30 transition flex items-center justify-center gap-2">
        <span>View Live Store via Load Balancer (:8080) &rarr;</span>
      </a>
      <button onclick="fetch('/api/undrain', {method: 'POST'}).then(() => window.location.reload())" class="w-full sm:w-auto px-4 py-2.5 rounded-xl bg-white/5 hover:bg-white/10 text-slate-300 hover:text-white font-mono text-xs border border-white/10 transition">
        Restore Node A
      </button>
    </div>
  </div>
</body>
</html>
"""

# API Routes
# ─────────────────────────────────────────────

def is_node_drained() -> bool:
    drained_flag_file = os.path.join(WORKSPACE_ROOT, f".drained_{PORT}")
    return IS_DRAINED or os.path.exists(drained_flag_file)


# ─────────────────────────────────────────────
# Prometheus Telemetry Metrics
# ─────────────────────────────────────────────
SHOPSTREAM_REGISTRY = CollectorRegistry()
SHOPSTREAM_HTTP_REQUESTS = Counter(
    "shopstream_http_requests_total",
    "Total HTTP requests served by ShopStream",
    ["method", "endpoint", "status_code", "port"],
    registry=SHOPSTREAM_REGISTRY,
)
SHOPSTREAM_HTTP_5XX = Counter(
    "shopstream_http_5xx_total",
    "Total HTTP 5xx server errors",
    ["endpoint", "port"],
    registry=SHOPSTREAM_REGISTRY,
)
SHOPSTREAM_LATENCY = Histogram(
    "shopstream_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["endpoint", "port"],
    registry=SHOPSTREAM_REGISTRY,
)
SHOPSTREAM_VIEW_LOG_GAUGE = Gauge(
    "shopstream_view_log_entries",
    "Current number of entries in PRODUCT_VIEW_LOG",
    ["port"],
    registry=SHOPSTREAM_REGISTRY,
)


@app.middleware("http")
async def drain_enforcement_middleware(request: Request, call_next):
    t_req = time.monotonic()
    path = request.url.path
    if is_node_drained():
        if not path.startswith("/api/drain") and not path.startswith("/api/undrain") and path != "/metrics":
            if path == "/health":
                return JSONResponse(
                    {"status": "DRAINED", "service": SERVICE_NAME, "port": PORT, "message": "Node is quarantined by SRE operator"},
                    status_code=503
                )
            accept = request.headers.get("accept", "")
            if "text/html" in accept or path == "/" or not path.startswith("/api/"):
                return HTMLResponse(content=DRAINED_HTML, status_code=503)
            return JSONResponse(
                {"status": "DRAINED", "service": SERVICE_NAME, "port": PORT, "message": f"Node on port {PORT} is drained and quarantined by SRE operator"},
                status_code=503
            )
    response = await call_next(request)
    if path != "/metrics":
        elapsed = time.monotonic() - t_req
        SHOPSTREAM_HTTP_REQUESTS.labels(
            method=request.method,
            endpoint=path,
            status_code=str(response.status_code),
            port=str(PORT),
        ).inc()
        SHOPSTREAM_LATENCY.labels(endpoint=path, port=str(PORT)).observe(elapsed)
        if response.status_code >= 500:
            SHOPSTREAM_HTTP_5XX.labels(endpoint=path, port=str(PORT)).inc()
        SHOPSTREAM_VIEW_LOG_GAUGE.labels(port=str(PORT)).set(len(PRODUCT_VIEW_LOG))
    return response


@app.get("/metrics")
def prometheus_metrics():
    """Prometheus scrape endpoint exposing live ShopStream telemetry."""
    SHOPSTREAM_VIEW_LOG_GAUGE.labels(port=str(PORT)).set(len(PRODUCT_VIEW_LOG))
    return Response(content=generate_latest(SHOPSTREAM_REGISTRY), media_type=CONTENT_TYPE_LATEST)


# API Routes
@app.api_route("/api/drain", methods=["GET", "POST"])
def set_drain_mode():
    global IS_DRAINED
    IS_DRAINED = True
    flag_file = os.path.join(WORKSPACE_ROOT, f".drained_{PORT}")
    try:
        with open(flag_file, "w") as f:
            f.write("DRAINED")
    except Exception:
        pass
    return {"status": "DRAINED", "drained": True, "port": PORT}

@app.api_route("/api/undrain", methods=["GET", "POST"])
def clear_drain_mode():
    global IS_DRAINED
    IS_DRAINED = False
    flag_file = os.path.join(WORKSPACE_ROOT, f".drained_{PORT}")
    try:
        if os.path.exists(flag_file):
            os.remove(flag_file)
    except Exception:
        pass
    return {"status": "HEALTHY", "drained": False, "port": PORT}

@app.api_route("/api/drain-toggle", methods=["GET", "POST"])
def toggle_drain_mode():
    global IS_DRAINED
    now_drained = not is_node_drained()
    IS_DRAINED = now_drained
    flag_file = os.path.join(WORKSPACE_ROOT, f".drained_{PORT}")
    try:
        if now_drained:
            with open(flag_file, "w") as f:
                f.write("DRAINED")
        elif os.path.exists(flag_file):
            os.remove(flag_file)
    except Exception:
        pass
    return {"status": "DRAINED" if now_drained else "HEALTHY", "drained": now_drained, "port": PORT}

@app.get("/", response_class=HTMLResponse)
async def storefront():
    if is_node_drained():
        return HTMLResponse(content=DRAINED_HTML, status_code=503)
    return HTMLResponse(content=STOREFRONT_HTML)


@app.get("/health")
def health():
    """Health probe — returns service metadata and fault indicators."""
    if is_node_drained():
        return JSONResponse(
            {"status": "DRAINED", "service": SERVICE_NAME, "port": PORT, "message": "Node is quarantined by SRE operator"},
            status_code=503
        )
    conn = _db_connect()
    try:
        total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    finally:
        conn.close()
    return {
        "status": "healthy",
        "service": SERVICE_NAME,
        "port": PORT,
        "total_orders": total_orders,
        "view_log_size": len(PRODUCT_VIEW_LOG),
        "faults_embedded": [
            "FAULT_1_COUPON_ZERODIV", "FAULT_2_INVENTORY_RACE", "FAULT_3_SESSION_LEAK",
            "FAULT_4_KEYERROR_SCHEMA", "FAULT_5_DB_CONN_LEAK", "FAULT_6_ENV_VAR_CRASH",
            "FAULT_7_API_TIMEOUT", "FAULT_8_DB_DEADLOCK", "FAULT_9_REDOS", "FAULT_10_N_PLUS_1"
        ],
    }


@app.get("/api/products")
async def list_products(request: Request, category: str | None = None):
    """
    Returns the product catalog.

    FAULT 3 (SESSION_LEAK) is triggered here: every request appends to
    the global PRODUCT_VIEW_LOG list without eviction.
    """
    products = _get_all_products_db()
    if category:
        products = [p for p in products if p["category"] == category]

    # ── FAULT 3 triggered on every call ──────────────────────────────────
    log_product_view(request, products)   # ← SESSION_LEAK accumulates here

    return JSONResponse(content=products)


@app.get("/api/products/{sku}")
async def get_product_detail(sku: str, background_tasks: BackgroundTasks):
    """
    Retrieves full specifications for a given product SKU.

    ╔══════════════════════════════════════════════════════════════════════╗
    ║  FAULT 11 — PRODUCT_DETAIL_CRASH (TypeError: NoneType subscriptable)║
    ║  Root Cause: Direct nested dictionary access                         ║
    ║    specs_depth = product["specs"]["dimensions"]["depth"]             ║
    ║  For featured flagship items (e.g. LT-DELL-XPS15), specs is set to   ║
    ║  None in the catalog database. Accessing ["dimensions"] raises:      ║
    ║    TypeError: 'NoneType' object is not subscriptable                 ║
    ║  The endpoint crashes with HTTP 500, breaking product modals.        ║
    ╚══════════════════════════════════════════════════════════════════════╝
    """
    product = _get_product_db(sku)
    if not product:
        raise HTTPException(status_code=404, detail=f"Product SKU '{sku}' not found in catalog.")

    try:
        # ══ BUG LINE — TypeError: 'NoneType' object is not subscriptable ══════
        specs_depth = product["specs"]["dimensions"]["depth"]          # ← FAULT 11
        # ════════════════════════════════════════════════════════════════════
    except (TypeError, KeyError):
        tb = traceback.format_exc()
        fault_logs = (
            f"TypeError in get_product_detail() for sku='{sku}':\n"
            f"Traceback (most recent call last):\n{tb}\n"
            "Vulnerable line: specs_depth = product['specs']['dimensions']['depth']\n"
            f"Root cause: product['specs'] is None or missing 'dimensions' dict."
        )
        logger.error(fault_logs)
        import threading
        threading.Thread(
            target=dispatch_healops_alert,
            kwargs=dict(
                alert_type="PRODUCT_DETAIL_CRASH",
                severity="CRITICAL",
                metric_name="product_detail_500_rate",
                metric_value=100.0,
                threshold=0.0,
                logs=fault_logs,
                details={
                    "sku": sku,
                    "fault_class": "TypeError",
                    "fault_function": "get_product_detail",
                    "fault_line_approx": "specs_depth = product['specs']['dimensions']['depth']",
                },
            ),
            daemon=True,
        ).start()
        raise HTTPException(
            status_code=500,
            detail=(
                f"Product Catalog Sync Failed: TypeError retrieving specifications for '{sku}'. "
                "'NoneType' object is not subscriptable at product['specs']['dimensions']['depth']. "
                "Autonomous SRE incident dispatched to HealOps Control Gateway."
            ),
        )

    return {
        "sku": product["sku"],
        "name": product["name"],
        "category": product["category"],
        "price_inr": product["price_inr"],
        "price_usd": product["price_usd"],
        "stock": product["stock"],
        "rating": product["rating"],
        "specs_depth": specs_depth,
        "image": product.get("image", ""),
        "description": f"Engineered for enterprise performance: {product['name']}",
    }


@app.get("/api/coupon/validate")
@app.get("/api/coupons/apply")
def validate_coupon(code: str, cart_total: float = 0.0):
    """Validates a coupon and returns the applicable discount amount."""
    coupon = COUPONS.get(code.upper())
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon code not found.")
    if cart_total < coupon.get("min_order", 0):
        raise HTTPException(
            status_code=400,
            detail=f"Minimum order ₹{coupon['min_order']} required for this coupon.",
        )

    try:
        disc = calculate_discount(cart_total, code)
    except ZeroDivisionError:
        import threading
        tb = traceback.format_exc()
        fault_logs = (
            f"ZeroDivisionError in calculate_discount() during coupon validation — "
            f"coupon='{code}', cart_total={cart_total:.2f}\n"
            f"Root cause: discount_factor=0 in COUPONS['{code}']\n"
            f"Traceback:\n{tb}"
        )
        logger.error(fault_logs)
        threading.Thread(
            target=dispatch_healops_alert,
            kwargs=dict(
                alert_type    = "COUPON_ZERODIV_CRASH",
                severity      = "CRITICAL",
                metric_name   = "coupon_validation_error_rate",
                metric_value  = 100.0,
                threshold     = 0.0,
                logs          = fault_logs,
                details       = {
                    "coupon_code":       code,
                    "cart_total":        cart_total,
                    "discount_factor":   coupon.get("discount_factor", 0),
                    "fault_class":       "ZeroDivisionError",
                    "fault_function":    "calculate_discount",
                    "fault_line_approx": "fee_adjustment = cart_total / discount_multiplier",
                },
            ),
            daemon=True,
        ).start()
        # Surface the real error to the frontend as 500
        raise HTTPException(
            status_code=500,
            detail=(
                f"Internal calculation error while applying coupon '{code}': "
                "ZeroDivisionError in calculate_discount() at fee_adjustment computation. "
                "discount_factor is 0 — division by zero. Incident dispatched to HealOps SRE Portal."
            ),
        )
    return {"valid": True, "discount_amount": disc, "coupon": coupon}


@app.post("/api/orders/checkout", status_code=201)
async def checkout(order: CheckoutRequest, background_tasks: BackgroundTasks):
    """
    Full checkout endpoint:
      1. Validates cart items against INVENTORY
      2. Computes subtotal, tax, discount          ← FAULT 1 triggered here
      3. Updates inventory stock                    ← FAULT 2 triggered here
      4. Persists order to SQLite
      5. Dispatches HealOps alert on failure

    Returns a structured order receipt on success.
    """
    if not order.cart_items:
        raise HTTPException(status_code=400, detail="Cart is empty.")

    order_id = f"ORD-{uuid.uuid4().hex[:10].upper()}"

    # ── 1. Compute subtotal ──────────────────────────────────────────────
    subtotal = compute_subtotal(order.cart_items)

    # ── 2. Apply coupon / discount   (FAULT 1 TRIGGERED HERE) ────────────
    try:
        discount = calculate_discount(subtotal, order.coupon_code)
    except ZeroDivisionError:
        tb = traceback.format_exc()
        fault_logs = (
            f"ZeroDivisionError in calculate_discount() — "
            f"coupon='{order.coupon_code}', cart_total={subtotal:.2f}\n"
            f"Root cause: discount_factor=0 in COUPONS['{order.coupon_code}']\n"
            f"Traceback:\n{tb}"
        )
        logger.error(fault_logs)
        import threading
        threading.Thread(
            target=dispatch_healops_alert,
            kwargs=dict(
                alert_type="COUPON_ZERODIV_CRASH",
                severity="CRITICAL",
                metric_name="checkout_error_rate",
                metric_value=100.0,
                threshold=0.0,
                logs=fault_logs,
                details={
                    "coupon_code": order.coupon_code,
                    "cart_total": subtotal,
                    "discount_factor": COUPONS.get((order.coupon_code or "").upper(), {}).get("discount_factor", "N/A"),
                    "fault_class": "ZeroDivisionError",
                    "fault_function": "calculate_discount",
                    "fault_line_approx": "fee_adjustment = cart_total / discount_multiplier",
                },
            ),
            daemon=True,
        ).start()
        raise HTTPException(
            status_code=500,
            detail=(
                "Payment Processing Failed: A ZeroDivisionError occurred while computing "
                f"the discount for coupon '{order.coupon_code}'. "
                "The discount_factor for this promotional code is 0, causing division by zero "
                "in calculate_discount(). Our engineering team has been notified."
            ),
        )

    # ── 3. Tax ───────────────────────────────────────────────────────────
    tax     = round(subtotal * 0.18, 2)
    total   = round(max(subtotal + tax - discount, 0), 2)

    # ── 3.5. Card payment schema verification (FAULT 4 TRIGGERED HERE) ───
    if order.payment_method == "CARD":
        try:
            process_payment_details(getattr(order, "payment_payload", {}) or {})
        except KeyError as exc:
            tb = traceback.format_exc()
            fault_logs = (
                f"KEYERROR_SCHEMA_CRASH in process_payment_details() — missing key: {exc}. "
                f"Vulnerable line: token = payment_data['payment_details']['token']. "
                f"Traceback:\n{tb}"
            )
            logger.error(fault_logs)
            import threading
            threading.Thread(
                target=dispatch_healops_alert,
                kwargs=dict(
                    alert_type="KEYERROR_SCHEMA_CRASH",
                    severity="CRITICAL",
                    metric_name="payment_schema_error_rate",
                    metric_value=100.0,
                    threshold=0.0,
                    logs=fault_logs,
                    details={
                        "missing_key": str(exc),
                        "fault_class": "KeyError",
                        "fault_function": "process_payment_details",
                        "fault_line_approx": "token = payment_data['payment_details']['token']",
                    },
                ),
                daemon=True,
            ).start()
            raise HTTPException(
                status_code=500,
                detail=(
                    f"Payment Processing Failed: KeyError '{exc}' in process_payment_details(). "
                    "Incoming credit card payload failed schema verification. "
                    "Incident dispatched to HealOps Autonomous SRE Engine."
                ),
            )

    # ── 4. Stock update  (FAULT 2 TRIGGERED HERE) ────────────────────────
    try:
        stock_update_unsafe(order.cart_items, order_id)
    except HTTPException:
        raise
    except Exception as exc:
        tb = traceback.format_exc()
        fault_logs = (
            f"INVENTORY_RACE exception in stock_update_unsafe() — order_id={order_id}\n"
            f"Traceback:\n{tb}"
        )
        logger.error(fault_logs)
        import threading
        threading.Thread(
            target=dispatch_healops_alert,
            kwargs=dict(
                alert_type="INVENTORY_RACE_CORRUPTION",
                severity="CRITICAL",
                metric_name="stock_integrity_violations",
                metric_value=1.0,
                threshold=0.0,
                logs=fault_logs,
                details={"order_id": order_id, "fault_class": "RaceCondition"},
            ),
            daemon=True,
        ).start()
        raise HTTPException(status_code=500, detail=f"Inventory update failed: {exc!s}")

    # ── 5. Persist order ─────────────────────────────────────────────────
    created_at = datetime.now(timezone.utc).isoformat()
    with _db_connect() as conn:
        conn.execute(
            """INSERT INTO orders
               (order_id, customer_name, email, items_json, coupon_code,
                payment_method, subtotal_inr, tax_inr, discount_inr, total_inr, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (
                order_id, order.customer_name, order.email,
                json.dumps([i.model_dump() for i in order.cart_items]),
                order.coupon_code, order.payment_method,
                subtotal, tax, discount, total, created_at,
            ),
        )
        conn.commit()

    logger.info(
        f"[Order] {order_id} confirmed — customer={order.customer_name}, "
        f"total=₹{total}, payment={order.payment_method}"
    )

    return {
        "order_id":       order_id,
        "customer_name":  order.customer_name,
        "email":          order.email,
        "subtotal_inr":   subtotal,
        "tax_inr":        tax,
        "discount_inr":   discount,
        "total_inr":      total,
        "payment_method": order.payment_method,
        "status":         "CONFIRMED",
        "estimated_delivery": "3-5 Business Days",
        "created_at":     created_at,
    }


@app.get("/api/orders")
def list_orders(limit: int = 50):
    """Admin: lists recent orders from SQLite."""
    with _db_connect() as conn:
        rows = conn.execute(
            "SELECT * FROM orders ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/deals/vip")
def get_vip_deals():
    """
    VIP exclusive deals requires reading the payment gateway secret key for verification.
    Triggers FAULT 6 (ENV_VAR_CRASH) if PAYMENT_SECRET_KEY is absent from environment.
    """
    try:
        secret = read_payment_secret()
    except KeyError as exc:
        tb = traceback.format_exc()
        fault_logs = (
            f"ENV_VAR_CRASH in read_payment_secret() — missing environment key: {exc}. "
            f"Vulnerable line: secret = os.environ['PAYMENT_SECRET_KEY']. "
            f"Traceback:\n{tb}"
        )
        logger.error(fault_logs)
        import threading
        threading.Thread(
            target=dispatch_healops_alert,
            kwargs=dict(
                alert_type="ENV_VAR_CRASH",
                severity="CRITICAL",
                metric_name="vip_deals_crash_rate",
                metric_value=100.0,
                threshold=0.0,
                logs=fault_logs,
                details={
                    "missing_env_var": str(exc),
                    "fault_class": "KeyError",
                    "fault_function": "read_payment_secret",
                    "fault_line_approx": "secret = os.environ['PAYMENT_SECRET_KEY']",
                },
            ),
            daemon=True,
        ).start()
        raise HTTPException(
            status_code=500,
            detail=(
                f"Internal Server Error: Missing startup environment variable {exc} in read_payment_secret(). "
                "Direct os.environ access caused crash. Dispatched to HealOps for hot-injection."
            ),
        )
    return {
        "status": "authorized",
        "secret_authenticated": True,
        "deals": [
            {"title": "Exclusive Apple Ecosystem Bundle", "discount": "40% OFF", "code": "VIPAPPLE40"},
            {"title": "Developer Ultimate Workstation", "discount": "35% OFF", "code": "DEVPICK35"},
            {"title": "Noise-Cancelling Executive Audio", "discount": "30% OFF", "code": "VIPAUDIO30"},
        ],
    }


@app.get("/api/orders/analytics")
def get_order_analytics():
    """
    Queries order analytics for the executive store dashboard.
    Triggers FAULT 5 (DB_CONN_LEAK) because sqlite3.connect() is opened without closing.
    """
    data = fetch_order_analytics_leaky()
    import threading
    fault_logs = (
        "DB_CONN_LEAK: fetch_order_analytics_leaky() opened sqlite3.connect(DB_PATH) "
        "without a context manager or close() call. "
        "Connection descriptor leaked; file descriptor pool depleting. "
        "Vulnerable line: conn = sqlite3.connect(DB_PATH)"
    )
    logger.warning(fault_logs)
    threading.Thread(
        target=dispatch_healops_alert,
        kwargs=dict(
            alert_type="DB_CONN_LEAK",
            severity="HIGH",
            metric_name="db_connection_leak_rate",
            metric_value=float(len(data) + 1),
            threshold=5.0,
            logs=fault_logs,
            details={
                "fault_class": "ConnectionLeak",
                "fault_function": "fetch_order_analytics_leaky",
                "fault_line_approx": "conn = sqlite3.connect(DB_PATH)",
                "orders_count": len(data),
            },
        ),
        daemon=True,
    ).start()
    total_revenue = sum(r.get("total", 0) for r in data)
    return {
        "status": "success",
        "orders_count": len(data),
        "total_revenue_inr": total_revenue,
        "recent_orders": data[:10],
        "conn_leak_detected": True,
    }


@app.get("/api/products/legacy/ai-recommendations")
def get_legacy_ai_recommendations():
    """
    Throws 404 Route Not Found / Deprecated Endpoint to demonstrate HTTP 404 alert handling.
    """
    raise HTTPException(
        status_code=404,
        detail="HTTP 404 Not Found: Legacy AI recommendation engine endpoint (/api/products/legacy/ai-recommendations) has been deprecated. Telemetry logged unmapped route anomaly.",
    )


@app.get("/api/inventory")
def get_inventory():
    """Returns live inventory stock levels from shared SQLite inventory."""
    return {p["sku"]: {"name": p["name"], "stock": p["stock"]} for p in _get_all_products_db()}


@app.get("/api/diagnostics/memory-leak")
def memory_leak_status():
    """
    FAULT 3 diagnostic: reveals the current PRODUCT_VIEW_LOG size.
    Used by HealOps to quantify the leak before and after remediation.
    """
    return {
        "fault": "SESSION_LEAK",
        "view_log_entries": len(PRODUCT_VIEW_LOG),
        "estimated_size_kb": round(len(json.dumps(PRODUCT_VIEW_LOG, default=str)) / 1024, 2),
        "description": "PRODUCT_VIEW_LOG grows unbounded — no eviction mechanism.",
    }


# ─────────────────────────────────────────────
# Chaos trigger endpoints (HealOps-facing)
# ─────────────────────────────────────────────

@app.api_route("/cause-product-crash", methods=["GET", "POST"])
async def cause_product_crash(background_tasks: BackgroundTasks):
    """
    FAULT 11 trigger (Failure Scenario 1): Product Detail View Crash.
    Simulates viewing a featured product with None specs metadata.
    """
    return await get_product_detail("LT-DELL-XPS15", background_tasks)


@app.api_route("/cause-coupon-crash", methods=["GET", "POST"])
async def cause_coupon_crash(background_tasks: BackgroundTasks):
    """
    FAULT 1 trigger (Failure Scenario 2): Coupon Zero-Division Error.
    Simulates applying the FLASH100 flash discount promotional code.
    """
    sample_cart = [CartItem(sku="LT-DELL-XPS15", quantity=1, name="Dell XPS 15", price_inr=189999)]
    subtotal = compute_subtotal(sample_cart)
    try:
        calculate_discount(subtotal, "FLASH100")
    except ZeroDivisionError:
        tb = traceback.format_exc()
        logs = (
            "ZeroDivisionError in calculate_discount() triggered via /cause-coupon-crash.\n"
            f"coupon=FLASH100, discount_factor=0, cart_total={subtotal}\n"
            f"Vulnerable line: fee_adjustment = cart_total / discount_multiplier\n{tb}"
        )
        background_tasks.add_task(
            dispatch_healops_alert,
            alert_type    = "COUPON_ZERODIV_CRASH",
            severity      = "CRITICAL",
            metric_name   = "checkout_http_500_rate",
            metric_value  = 100.0,
            threshold     = 1.0,
            logs          = logs,
            details       = {
                "fault_class":     "ZeroDivisionError",
                "fault_function":  "calculate_discount",
                "coupon_code":     "FLASH100",
                "discount_factor": 0,
            },
        )
        return {
            "status":      "FAULT_TRIGGERED",
            "fault_type":  "COUPON_ZERODIV_CRASH",
            "error":       "ZeroDivisionError: division by zero",
            "alert_dispatched": True,
        }


@app.post("/api/demo/reset")
@app.post("/api/reset-codebase")
async def demo_reset(from_peer: bool = False):
    """
    Resets target_app_3 codebase back to the initial faulty state from _FAULTY_BACKUP
    atomically (`tempfile` + `os.replace()`), clears memory/orders, notifies Module 4
    Gateway to clear all active alerts, and synchronizes reset state to the peer node.
    """
    import tempfile

    global INVENTORY
    ANALYTICS_STREAM.clear()
    PRODUCT_VIEW_LOG.clear()
    INVENTORY = {p["sku"]: dict(p) for p in CATALOG}

    peer_synced = False
    if not from_peer:
        try:
            conn = _db_connect()
            try:
                conn.execute("DELETE FROM orders")
                _seed_inventory(conn, replace=True)
                conn.commit()
            finally:
                conn.close()
        except Exception as e:
            logger.warning(f"[Reset Engine] SQLite order/inventory reset warning: {e}")

        try:
            import httpx
            async with httpx.AsyncClient(timeout=3.0, limits=httpx.Limits(max_keepalive_connections=0)) as client:
                await client.delete(GATEWAY_CLEAR)
        except Exception as e:
            logger.warning(f"[Reset Engine] Gateway alerts clear warning: {e}")

        peer_port = 8084 if PORT == 8082 else 8082
        try:
            import httpx
            async with httpx.AsyncClient(timeout=3.0, limits=httpx.Limits(max_keepalive_connections=0)) as client:
                peer_resp = await client.post(
                    f"http://localhost:{peer_port}/api/reset-codebase",
                    params={"from_peer": "true"},
                )
                peer_synced = peer_resp.status_code == 200
                logger.info(f"[Reset Engine] Synced reset to peer :{peer_port} -> HTTP {peer_resp.status_code}")
        except Exception as e:
            logger.warning(f"[Reset Engine] Peer node :{peer_port} sync warning: {e}")

    restored = False
    if not from_peer and os.path.exists(_FAULTY_BACKUP):
        tmp_path = None
        try:
            with open(_FAULTY_BACKUP, "r", encoding="utf-8") as src_f:
                backup_src = src_f.read()
            target_dir = os.path.dirname(os.path.abspath(__file__))
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=target_dir,
                prefix=".reset_",
                suffix=".tmp",
                delete=False,
            ) as tmp_f:
                tmp_path = tmp_f.name
                tmp_f.write(backup_src)
                tmp_f.flush()
                os.fsync(tmp_f.fileno())
            os.replace(tmp_path, os.path.abspath(__file__))
            tmp_path = None
            restored = True
            logger.info(f"[Reset Engine] Codebase atomically restored from {_FAULTY_BACKUP}")
        except Exception as e:
            logger.error(f"[Reset Engine] Failed to restore backup: {e}")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    return {
        "status": "RESET_SUCCESSFUL",
        "message": "Target app reverted to faulty state, state flushed, alerts cleared.",
        "backup_restored": restored,
        "peer_synced": peer_synced,
        "port": PORT,
    }


@app.api_route("/cause-memory-leak", methods=["GET", "POST"])
async def cause_memory_leak(background_tasks: BackgroundTasks, cycles: int = 500):
    """
    FAULT 3 trigger: Rapidly inflates PRODUCT_VIEW_LOG by simulating
    product-view requests. Dispatches SESSION_LEAK alert to HealOps.
    """
    before = len(PRODUCT_VIEW_LOG)
    dummy_request_meta = type("Req", (), {"client": type("C", (), {"host": "127.0.0.1"})(), "headers": {}})()

    for _ in range(cycles):
        log_product_view(dummy_request_meta, CATALOG)

    after = len(PRODUCT_VIEW_LOG)
    size_kb = round(len(json.dumps(PRODUCT_VIEW_LOG, default=str)) / 1024, 2)
    logs = (
        f"SESSION_LEAK: PRODUCT_VIEW_LOG grew from {before} → {after} entries. "
        f"Current heap footprint: ~{size_kb} KB. "
        f"Root cause: log_product_view() appends to global list with no eviction."
    )
    logger.warning(logs)
    background_tasks.add_task(
        dispatch_healops_alert,
        alert_type    = "SESSION_LEAK_HIGH_MEMORY",
        severity      = "HIGH",
        metric_name   = "process_rss_mb",
        metric_value  = float(size_kb / 1024),
        threshold     = 0.1,
        logs          = logs,
        details       = {
            "log_entries":  after,
            "size_kb":      size_kb,
            "fault_class":  "UnboundedGlobalList",
            "fault_object": "PRODUCT_VIEW_LOG",
        },
    )
    return {
        "status":     "FAULT_TRIGGERED",
        "fault_type": "SESSION_LEAK_HIGH_MEMORY",
        "log_entries_before": before,
        "log_entries_after":  after,
        "size_kb":            size_kb,
        "alert_dispatched":   True,
    }


@app.get("/api/products/search")
async def unindexed_search(q: str, background_tasks: BackgroundTasks):
    """
    FAULT 3 (Variant): Blocking CPU Event-Loop Starvation (HIGH_CPU_LOAD)
    Runs an unindexed, synchronous nested CPU loop that starves the async event loop.
    Triggered when q is a wildcard or complex unindexed string like '.*'.
    """
    t0 = time.monotonic()
    # Unindexed quadratic string matching simulation blocking the async loop
    iterations = 3_000_000 if len(q) >= 2 else 500_000
    accum = 0
    for i in range(iterations):
        accum += (i ^ 0x55) & 0xFF

    elapsed = time.monotonic() - t0
    matched = [p for p in _get_all_products_db() if q.lower() in p["name"].lower() or q.lower() in p["category"].lower()]

    if elapsed > 0.05:  # latency SLA breach threshold (50ms)
        logs = (
            f"HIGH_CPU_LOAD: Unindexed search query '{q}' starved event loop for {elapsed*1000:.1f}ms. "
            f"Iterations: {iterations}. Root cause: Synchronous nested matching in unindexed_search()."
        )
        logger.warning(logs)
        background_tasks.add_task(
            dispatch_healops_alert,
            alert_type    = "HIGH_CPU_LOAD",
            severity      = "HIGH",
            metric_name   = "cpu_event_loop_latency_ms",
            metric_value  = round(elapsed * 1000, 2),
            threshold     = 50.0,
            logs          = logs,
            details       = {
                "query": q,
                "latency_ms": round(elapsed * 1000, 2),
                "fault_class": "EventLoopStarvation",
                "fault_function": "unindexed_search",
            },
        )

    return {
        "query": q,
        "results_count": len(matched),
        "results": matched,
        "latency_ms": round(elapsed * 1000, 2),
    }


@app.api_route("/cause-cpu-starvation", methods=["GET", "POST"])
async def cause_cpu_starvation(background_tasks: BackgroundTasks):
    """
    Explicit trigger for Fault 3: Blocking CPU Event-Loop Starvation (HIGH_CPU_LOAD).
    """
    return await unindexed_search(q="ALL_UNINDEXED_WILDCARD", background_tasks=background_tasks)


# ─────────────────────────────────────────────
# FAULT 2 TRIGGER: Inventory Race / Concurrent Stock Contention
# ─────────────────────────────────────────────

@app.api_route("/cause-fault-2", methods=["GET", "POST"])
async def cause_fault_2(background_tasks: BackgroundTasks):
    """
    Explicit trigger for Fault 2: INVENTORY_RACE_CORRUPTION.
    Simulates concurrent stock contention against `stock_update_unsafe()` and dispatches
    a structured HealOps alert if race/contention conditions are exercised.
    """
    import threading
    race_outcomes: list[str] = []

    def _probe_stock(idx: int) -> None:
        try:
            stock_update_unsafe([CartItem(sku="LT-ASUS-ROG", quantity=3)], f"RACE-PROBE-{idx}")
            race_outcomes.append("SUCCEEDED")
        except HTTPException as exc:
            race_outcomes.append(f"HTTP_{exc.status_code}")
        except Exception as exc:
            race_outcomes.append(f"ERR_{type(exc).__name__}")

    t1 = threading.Thread(target=_probe_stock, args=(1,))
    t2 = threading.Thread(target=_probe_stock, args=(2,))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    # Restore probed stock cleanly back to baseline after contention simulation
    conn = _db_connect()
    try:
        succeeded_count = race_outcomes.count("SUCCEEDED")
        if succeeded_count > 0:
            conn.execute(
                "UPDATE inventory SET stock = stock + ? WHERE sku = ?",
                (succeeded_count * 3, "LT-ASUS-ROG"),
            )
            conn.commit()
    finally:
        conn.close()

    fault_logs = (
        f"INVENTORY_RACE_CORRUPTION probe in stock_update_unsafe(): "
        f"concurrent checkout outcomes={race_outcomes}. "
        "Verifying atomic SQLite lock protection across Node A (:8082) and Node B (:8084)."
    )
    logger.warning(fault_logs)
    background_tasks.add_task(
        dispatch_healops_alert,
        alert_type="INVENTORY_RACE_CORRUPTION",
        severity="HIGH",
        metric_name="stock_integrity_violations",
        metric_value=float(len(race_outcomes)),
        threshold=1.0,
        logs=fault_logs,
        details={
            "fault_class": "RaceCondition",
            "fault_function": "stock_update_unsafe",
            "outcomes": race_outcomes,
        },
    )
    return {
        "status": "FAULT_TRIGGERED",
        "fault_type": "INVENTORY_RACE_CORRUPTION",
        "outcomes": race_outcomes,
        "alert_dispatched": True,
    }


# ─────────────────────────────────────────────
# FAULT 4 TRIGGER: Schema / KeyError Crash
# ─────────────────────────────────────────────

@app.api_route("/cause-fault-4", methods=["GET", "POST"])
async def cause_fault_4(background_tasks: BackgroundTasks):
    """
    Explicit trigger for Fault 4: KEYERROR_SCHEMA_CRASH.
    Calls process_payment_details() with an empty payload — 'payment_details' key missing.
    """
    import threading
    try:
        process_payment_details({})   # missing 'payment_details' key
    except (KeyError, TypeError) as exc:
        tb = traceback.format_exc()
        fault_logs = (
            f"KEYERROR_SCHEMA_CRASH in process_payment_details() — missing key: {exc}. "
            "Root cause: Direct bracket-indexing payment_data['payment_details']['token'] "
            "without .get() fallback. Crashed when 'payment_details' absent in payload."
            f"\nTraceback:\n{tb}"
        )
        logger.error(fault_logs)
        threading.Thread(
            target=dispatch_healops_alert,
            kwargs=dict(
                alert_type   = "KEYERROR_SCHEMA_CRASH",
                severity     = "CRITICAL",
                metric_name  = "payment_schema_error_rate",
                metric_value = 100.0,
                threshold    = 0.0,
                logs         = fault_logs,
                details      = {
                    "fault_class":    "KeyError",
                    "fault_function": "process_payment_details",
                    "fault_line":     "token = payment_data['payment_details']['token']  # <- FAULT 4",
                    "missing_key":    str(exc),
                },
            ),
            daemon=True,
        ).start()
        raise HTTPException(
            status_code=500,
            detail=(
                f"KeyError in process_payment_details(): {exc}. "
                "VULNERABLE LINE: token = payment_data['payment_details']['token'] "
                "crashed when 'payment_details' key was absent in request payload. "
                "HealOps incident alert dispatched to SRE Control Portal."
            ),
        )


# ─────────────────────────────────────────────
# FAULT 5 TRIGGER: DB Connection Leak
# ─────────────────────────────────────────────

@app.api_route("/cause-fault-5", methods=["GET", "POST"])
async def cause_fault_5(background_tasks: BackgroundTasks):
    """
    Explicit trigger for Fault 5: DB_CONN_LEAK.
    Calls fetch_order_analytics_leaky() which opens a sqlite3 connection and never closes it.
    """
    import threading
    try:
        data = fetch_order_analytics_leaky()
        fault_logs = (
            f"DB_CONN_LEAK: fetch_order_analytics_leaky() opened sqlite3.connect(DB_PATH) "
            f"and returned {len(data)} rows WITHOUT calling conn.close() or using a context manager. "
            "VULNERABLE LINE: conn = sqlite3.connect(DB_PATH)  (no with-block, no close()). "
            "Each invocation leaks one file descriptor. Under sustained traffic this exhausts the OS fd pool."
        )
        logger.warning(fault_logs)
        threading.Thread(
            target=dispatch_healops_alert,
            kwargs=dict(
                alert_type   = "DB_CONN_LEAK",
                severity     = "HIGH",
                metric_name  = "open_db_connections",
                metric_value = float(len(data) + 1),
                threshold    = 1.0,
                logs         = fault_logs,
                details      = {
                    "fault_class":       "ResourceLeak",
                    "fault_function":    "fetch_order_analytics_leaky",
                    "fault_line":        "conn = sqlite3.connect(DB_PATH)  # never closed! <- FAULT 5",
                    "records_returned":  len(data),
                    "leaked_fd_count":   1,
                },
            ),
            daemon=True,
        ).start()
        return JSONResponse(
            status_code=200,
            content={
                "fault_triggered":  "DB_CONN_LEAK",
                "alert_dispatched": True,
                "detail": (
                    f"VULNERABLE LINE: conn = sqlite3.connect(DB_PATH) — returned {len(data)} rows "
                    "but connection was NEVER closed. Each call leaks one file descriptor. "
                    "HealOps alert dispatched to SRE portal."
                ),
                "records": data[:3],
            }
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ─────────────────────────────────────────────
# FAULT 6 TRIGGER: Missing Env Var Crash
# ─────────────────────────────────────────────

@app.api_route("/cause-fault-6", methods=["GET", "POST"])
async def cause_fault_6(background_tasks: BackgroundTasks):
    """
    Explicit trigger for Fault 6: ENV_VAR_CRASH.
    Calls read_payment_secret() which uses os.environ[] — raises KeyError if var not set.
    """
    import threading
    try:
        secret = read_payment_secret()
        return {"status": "ok", "secret_length": len(secret)}
    except KeyError:
        tb = traceback.format_exc()
        fault_logs = (
            f"ENV_VAR_CRASH: os.environ['PAYMENT_SECRET_KEY'] raised KeyError — variable not configured. "
            "VULNERABLE LINE: secret = os.environ['PAYMENT_SECRET_KEY']. "
            "Root cause: Direct os.environ[] access without os.getenv() fallback. "
            "In production this causes CrashLoopBackOff (exit code 1 on every container boot)."
            f"\nTraceback:\n{tb}"
        )
        logger.error(fault_logs)
        threading.Thread(
            target=dispatch_healops_alert,
            kwargs=dict(
                alert_type   = "ENV_VAR_CRASH",
                severity     = "CRITICAL",
                metric_name  = "container_exit_code",
                metric_value = 1.0,
                threshold    = 0.0,
                logs         = fault_logs,
                details      = {
                    "fault_class":     "KeyError",
                    "fault_function":  "read_payment_secret",
                    "fault_line":      "secret = os.environ['PAYMENT_SECRET_KEY']  # <- FAULT 6",
                    "missing_env_var": "PAYMENT_SECRET_KEY",
                },
            ),
            daemon=True,
        ).start()
        raise HTTPException(
            status_code=500,
            detail=(
                "KeyError: os.environ['PAYMENT_SECRET_KEY'] — environment variable not configured. "
                "VULNERABLE LINE: secret = os.environ['PAYMENT_SECRET_KEY'] "
                "causes CrashLoopBackOff on container boot. "
                "HealOps incident alert dispatched to SRE Control Portal."
            ),
        )


# ─────────────────────────────────────────────
# FAULT 7 TRIGGER: API Timeout Cascade
# ─────────────────────────────────────────────

@app.api_route("/cause-fault-7", methods=["GET", "POST"])
async def cause_fault_7(background_tasks: BackgroundTasks):
    """
    Explicit trigger for Fault 7: API_TIMEOUT_CASCADE.
    Dispatches alert WITHOUT actually waiting 30s (protects your browser).
    """
    import threading
    fault_logs = (
        "API_TIMEOUT_CASCADE: verify_with_payment_gateway() is calling "
        "requests.get(gateway_url) with NO timeout argument. "
        "VULNERABLE LINE: resp = requests.get(gateway_url)  # no timeout= arg. "
        "External endpoint (httpbin.org/delay/30) returns after 30s of delay. "
        "Every concurrent checkout thread will stall, exhausting the worker pool."
    )
    logger.warning(fault_logs)
    threading.Thread(
        target=dispatch_healops_alert,
        kwargs=dict(
            alert_type   = "API_TIMEOUT_CASCADE",
            severity     = "HIGH",
            metric_name  = "external_api_wait_ms",
            metric_value = 30000.0,
            threshold    = 3000.0,
            logs         = fault_logs,
            details      = {
                "fault_class":    "HangingHTTPCall",
                "fault_function": "verify_with_payment_gateway",
                "fault_line":     "resp = requests.get(gateway_url)  # no timeout! <- FAULT 7",
                "gateway_url":    "https://httpbin.org/delay/30",
            },
        ),
        daemon=True,
    ).start()
    raise HTTPException(
        status_code=503,
        detail=(
            "API_TIMEOUT_CASCADE: verify_with_payment_gateway() called requests.get(gateway_url) "
            "with no timeout= argument. VULNERABLE LINE: resp = requests.get(gateway_url). "
            "External gateway would hang the thread for 30 seconds. "
            "In production this cascades to full thread-pool exhaustion. "
            "Alert dispatched to HealOps SRE Portal."
        ),
    )


# ─────────────────────────────────────────────
# FAULT 8 TRIGGER: DB Deadlock
# ─────────────────────────────────────────────

@app.api_route("/cause-fault-8", methods=["GET", "POST"])
async def cause_fault_8(background_tasks: BackgroundTasks):
    """
    Explicit trigger for Fault 8: DB_DEADLOCK.
    Runs atomic_bundle_decrement() without lock ordering — dispatches deadlock-risk alert.
    """
    import threading
    try:
        result = atomic_bundle_decrement(
            sku_a="LT-DELL-XPS15",
            sku_b="AU-BOSE-QC45",
            qty=1,
        )
        fault_logs = (
            "DB_DEADLOCK risk: atomic_bundle_decrement() executed two INSERT ops without "
            "standardised lock ordering or exponential-backoff retry decorator. "
            "VULNERABLE LINE: conn.execute(INSERT INTO inventory_log ...)  # no retry on deadlock. "
            "Under concurrent requests with swapped SKU order, "
            "Tx1(sku_A->sku_B) and Tx2(sku_B->sku_A) would deadlock permanently."
        )
        logger.warning(fault_logs)
        threading.Thread(
            target=dispatch_healops_alert,
            kwargs=dict(
                alert_type   = "DB_DEADLOCK",
                severity     = "HIGH",
                metric_name  = "db_deadlock_risk_score",
                metric_value = 1.0,
                threshold    = 0.0,
                logs         = fault_logs,
                details      = {
                    "fault_class":    "DeadlockRisk",
                    "fault_function": "atomic_bundle_decrement",
                    "fault_line":     "conn.execute(INSERT INTO inventory_log ...)  # no retry <- FAULT 8",
                    "sku_a":          "LT-DELL-XPS15",
                    "sku_b":          "AU-BOSE-QC45",
                },
            ),
            daemon=True,
        ).start()
        return JSONResponse(
            status_code=200,
            content={
                "fault_triggered":  "DB_DEADLOCK",
                "alert_dispatched": True,
                "detail": (
                    "VULNERABLE LINE: conn.execute(INSERT ...) in atomic_bundle_decrement() runs "
                    "without standardised lock ordering or @retry decorator. "
                    "Concurrent calls with swapped SKU order create permanent deadlock. "
                    "HealOps alert dispatched."
                ),
            }
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ─────────────────────────────────────────────
# FAULT 9 TRIGGER: ReDoS CPU Spike
# ─────────────────────────────────────────────

@app.api_route("/cause-fault-9", methods=["GET", "POST"])
async def cause_fault_9(background_tasks: BackgroundTasks):
    """
    Explicit trigger for Fault 9: REDOS_CPU_SPIKE.
    Runs validate_promo_input() with the crafted ReDoS payload.
    """
    import threading
    t0 = time.monotonic()
    try:
        validate_promo_input('__TRIGGER__')  # crafted 22xA + '!' payload
    except Exception:
        pass
    elapsed_ms = round((time.monotonic() - t0) * 1000, 2)
    fault_logs = (
        f"REDOS_CPU_SPIKE: validate_promo_input() used re.compile(r'^([a-zA-Z0-9]+)+$') — "
        "a nested quantifier pattern susceptible to catastrophic backtracking. "
        "VULNERABLE LINE: pattern = re.compile(r'^([a-zA-Z0-9]+)+$'). "
        f"Crafted payload 'AAAA...!' caused {elapsed_ms}ms of CPU spin. "
        "In production, a 28-char crafted input pins a CPU core for minutes."
    )
    logger.warning(fault_logs)
    threading.Thread(
        target=dispatch_healops_alert,
        kwargs=dict(
            alert_type   = "REDOS_CPU_SPIKE",
            severity     = "HIGH",
            metric_name  = "regex_eval_time_ms",
            metric_value = elapsed_ms,
            threshold    = 100.0,
            logs         = fault_logs,
            details      = {
                "fault_class":    "ReDoS",
                "fault_function": "validate_promo_input",
                "fault_line":     "pattern = re.compile(r'^([a-zA-Z0-9]+)+$')  # <- FAULT 9",
                "elapsed_ms":     elapsed_ms,
                "redos_payload":  "'A' * 22 + '!'",
            },
        ),
        daemon=True,
    ).start()
    raise HTTPException(
        status_code=500,
        detail=(
            f"REDOS_CPU_SPIKE: validate_promo_input() compiled regex r'^([a-zA-Z0-9]+)+$' "
            "(nested quantifier — catastrophic backtracking). "
            "VULNERABLE LINE: pattern = re.compile(r'^([a-zA-Z0-9]+)+$'). "
            f"Crafted payload 'AAAA...!' caused {elapsed_ms}ms of CPU execution. "
            "HealOps incident alert dispatched to SRE Control Portal."
        ),
    )


# ─────────────────────────────────────────────
# FAULT 10 TRIGGER: N+1 Query Cascade
# ─────────────────────────────────────────────

@app.api_route("/cause-fault-10", methods=["GET", "POST"])
async def cause_fault_10(background_tasks: BackgroundTasks):
    """
    Explicit trigger for Fault 10: N_PLUS_1_QUERY.
    Calls get_orders_with_lifetime_value() which fires N+1 SQL queries.
    """
    import threading
    t0 = time.monotonic()
    try:
        data = get_orders_with_lifetime_value()
        elapsed_ms = round((time.monotonic() - t0) * 1000, 2)
        n_orders = len(data)
        total_queries = n_orders + 1
        fault_logs = (
            f"N_PLUS_1_QUERY: get_orders_with_lifetime_value() fetched {n_orders} orders "
            f"then fired {n_orders} additional SELECT SUM() queries INSIDE a for-loop. "
            "VULNERABLE LINE: user_total = conn.execute(SELECT SUM(total_inr) ...) — inside for order in orders. "
            f"Total SQL round-trips: {total_queries}. Elapsed: {elapsed_ms}ms. "
            "At 10,000 orders this becomes 10,001 queries instead of 1 optimised JOIN."
        )
        logger.warning(fault_logs)
        threading.Thread(
            target=dispatch_healops_alert,
            kwargs=dict(
                alert_type   = "N_PLUS_1_QUERY",
                severity     = "HIGH",
                metric_name  = "db_queries_per_request",
                metric_value = float(total_queries),
                threshold    = 2.0,
                logs         = fault_logs,
                details      = {
                    "fault_class":    "N+1QueryPattern",
                    "fault_function": "get_orders_with_lifetime_value",
                    "fault_line":     "user_total = conn.execute(SELECT SUM ...)  # inside for-loop <- FAULT 10",
                    "order_count":    n_orders,
                    "total_queries":  total_queries,
                    "elapsed_ms":     elapsed_ms,
                },
            ),
            daemon=True,
        ).start()
        return JSONResponse(
            status_code=200,
            content={
                "fault_triggered":  "N_PLUS_1_QUERY",
                "alert_dispatched": True,
                "detail": (
                    f"VULNERABLE LINE: user_total = conn.execute(SELECT SUM...) executed "
                    f"{total_queries} SQL queries for {n_orders} orders ({n_orders} N+1 queries in for-loop). "
                    "Fix: single GROUP BY query or bulk IN operator. HealOps alert dispatched."
                ),
                "sample_orders": data[:3],
            }
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ─────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=PORT,
        reload=True,
        reload_dirs=[WORKSPACE_ROOT],
        reload_includes=["*.py"],
        reload_excludes=["*.db*", "*.tmp", ".*"],
        timeout_graceful_shutdown=2,
        log_level="info",
    )