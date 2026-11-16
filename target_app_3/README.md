# ShopStream — target_app_3

> **HealOps Chaos Target v3.0** — Production-Grade E-Commerce Storefront

---

## Overview

ShopStream is a fully functional, single-file FastAPI e-commerce backend serving a Tailwind CSS + Vanilla JS storefront. It replaces the simple `target_app_2` memory-leak simulation with a realistic production application containing **3 embedded, defensible engineering faults** that HealOps can detect, diagnose, and autonomously patch.

| Property | Value |
|---|---|
| **Port** | `8082` |
| **Location** | `d:\HealOps\target_app_3\main.py` |
| **Database** | SQLite (`target_app_3/shopstream.db`) — auto-created on first run |
| **Frontend** | Tailwind CSS + Vanilla JS (served inline at `GET /`) |

---

## Start the Application

```bash
# From the HealOps project root
cd D:\HealOps
venv\Scripts\python.exe -m uvicorn target_app_3.main:app --host 0.0.0.0 --port 8082 --reload
```

Then open: **http://localhost:8082/**

---

## Embedded Engineering Faults

### Fault 1 — `COUPON_ZERODIV_CRASH` (ZeroDivisionError)

| Detail | Value |
|---|---|
| **Function** | `calculate_discount()` — line ~370 |
| **Trigger** | Apply coupon `SAVE100` or `ZEROFEES` at checkout |
| **Root Cause** | `discount_factor = 0` in the coupon DB; code divides `cart_total / discount_multiplier` without a zero-guard |
| **Symptom** | `ZeroDivisionError` → `HTTP 500` on every checkout using those coupons |
| **HealOps alert** | `COUPON_ZERODIV_CRASH` |
| **Chaos endpoint** | `POST http://localhost:8082/cause-coupon-crash` |

**Vulnerable line:**
```python
fee_adjustment = cart_total / discount_multiplier  # Crashes when discount_multiplier == 0
```

**Correct fix:**
```python
if discount_multiplier == 0:
    return 0.0
fee_adjustment = cart_total / discount_multiplier
```

---

### Fault 2 — `INVENTORY_RACE` (Race Condition / Silent Data Corruption)

| Detail | Value |
|---|---|
| **Function** | `stock_update_unsafe()` — line ~420 |
| **Trigger** | Concurrent `POST /api/orders/checkout` requests for the same low-stock item |
| **Root Cause** | Read-Modify-Write on `INVENTORY[sku]["stock"]` with no `threading.Lock`. Two threads read the same stock value and both write it back, overselling the item. |
| **Symptom** | Negative stock; items sold beyond available quantity (silent data corruption — no exception raised in normal flow) |
| **HealOps alert** | `INVENTORY_RACE_CORRUPTION` |

**Vulnerable pattern:**
```python
current_stock = INVENTORY[sku]["stock"]      # read   (both threads see 1)
new_stock     = current_stock - qty          # modify (both compute 0)
INVENTORY[sku]["stock"] = new_stock          # write  (one overwrites the other)
```

**Correct fix:**
```python
import threading
_inventory_lock = threading.Lock()
with _inventory_lock:
    current_stock = INVENTORY[sku]["stock"]
    if current_stock < qty:
        raise HTTPException(409, "Out of stock")
    INVENTORY[sku]["stock"] = current_stock - qty
```

---

### Fault 3 — `SESSION_LEAK` (Unbounded Global List / Memory Leak)

| Detail | Value |
|---|---|
| **Function** | `log_product_view()` — line ~460 |
| **Trigger** | Any call to `GET /api/products` (storefront auto-polls every page load) |
| **Root Cause** | `PRODUCT_VIEW_LOG.append(...)` with no eviction, `maxlen`, or expiry. Each entry is ~4 KB. |
| **Symptom** | RSS grows continuously; ~14 MB/hour → OOMKill within days on a constrained pod |
| **HealOps alert** | `SESSION_LEAK_HIGH_MEMORY` |
| **Chaos endpoint** | `POST http://localhost:8082/cause-memory-leak?cycles=500` |
| **Diagnostic** | `GET http://localhost:8082/api/diagnostics/memory-leak` |

**Vulnerable line:**
```python
PRODUCT_VIEW_LOG.append({...})   # ← never evicted
```

**Correct fix:**
```python
from collections import deque
PRODUCT_VIEW_LOG = deque(maxlen=1000)   # ring buffer — oldest entries auto-dropped
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Full e-commerce storefront (HTML) |
| `GET` | `/health` | Health probe + fault indicators |
| `GET` | `/api/products` | Product catalog (triggers Fault 3) |
| `GET` | `/api/coupon/validate` | Coupon validation (triggers Fault 1) |
| `POST` | `/api/orders/checkout` | Full checkout (triggers Fault 1 + 2) |
| `GET` | `/api/orders` | List all orders (admin) |
| `GET` | `/api/inventory` | Live stock levels |
| `GET` | `/api/diagnostics/memory-leak` | Fault 3 status |
| `POST` | `/cause-coupon-crash` | HealOps trigger for Fault 1 |
| `POST` | `/cause-memory-leak` | HealOps trigger for Fault 3 |

---

## HealOps Integration

When a fault fires, `dispatch_healops_alert()` POSTs a structured alert to:
```
http://localhost:8000/api/v1/alerts/
```

The alert payload exactly matches the `AlertPayload` schema defined in `common/schemas/telemetry.py`, so Module 2 AI Diagnostics, the Streamlit dashboard, and the HTML Control Portal all process it identically to `target_app_2`.
