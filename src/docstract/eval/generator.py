"""Deterministic synthetic receipt generator.

Produces (receipt_text, ground_truth) pairs in English and Italian layouts.
Seeded, so eval runs are reproducible. Synthetic data avoids any licensing
issues and gives exact ground truth for free; the obvious roadmap step is to
add a real scanned-receipt set (e.g. SROIE) behind the same interface.
"""

from __future__ import annotations

import random
from typing import Any

MERCHANTS_EN = [
    ("GREEN VALLEY MARKET", "12 Elm Street, Springfield"),
    ("CITY HARDWARE", "44 Main Road, Riverton"),
    ("BLUE FOX CAFE", "7 Harbor Lane, Portsmouth"),
]
MERCHANTS_IT = [
    ("SUPERMERCATO ROSSI", "Via Garibaldi 12, Rho (MI)"),
    ("FERRAMENTA BIANCHI", "Corso Italia 44, Milano"),
    ("BAR CENTRALE", "Piazza Duomo 7, Legnano"),
]
PRODUCTS_EN = ["Milk 1L", "Bread", "Olive Oil", "Coffee Beans", "Paper Towels", "Batteries AA"]
PRODUCTS_IT = ["Latte 1L", "Pane", "Olio EVO", "Caffe Macinato", "Carta Cucina", "Pile AA"]


def _fmt_amount(value: float, italian: bool) -> str:
    s = f"{value:.2f}"
    return s.replace(".", ",") if italian else s


def generate_receipt(rng: random.Random) -> tuple[str, dict[str, Any]]:
    italian = rng.random() < 0.5
    merchants = MERCHANTS_IT if italian else MERCHANTS_EN
    products = PRODUCTS_IT if italian else PRODUCTS_EN
    name, address = rng.choice(merchants)

    n_items = rng.randint(2, 5)
    items = []
    for product in rng.sample(products, n_items):
        qty = rng.randint(1, 3)
        unit = round(rng.uniform(0.8, 14.0), 2)
        items.append(
            {
                "description": product,
                "quantity": float(qty),
                "unit_price": unit,
                "total_price": round(qty * unit, 2),
            }
        )
    subtotal = round(sum(i["total_price"] for i in items), 2)
    tax = round(subtotal * 0.10, 2)
    total = round(subtotal + tax, 2)

    day = rng.randint(1, 28)
    month = rng.randint(1, 12)
    year = rng.randint(2024, 2026)
    hour, minute = rng.randint(8, 21), rng.randint(0, 59)
    date_iso = f"{year:04d}-{month:02d}-{day:02d}"
    date_printed = f"{day:02d}/{month:02d}/{year}" if italian else date_iso
    time_printed = f"{hour:02d}:{minute:02d}"
    payment = rng.choice(["cash", "card"])

    lines = [name, address, ""]
    lines.append(f"{'Data' if italian else 'Date'}: {date_printed}  {time_printed}")
    lines.append("-" * 32)
    for it in items:
        qty = int(it["quantity"])
        lines.append(
            f"{it['description']:<18} x{qty} "
            f"{_fmt_amount(it['unit_price'], italian):>6} "
            f"{_fmt_amount(it['total_price'], italian):>7}"
        )
    lines.append("-" * 32)
    if italian:
        lines.append(f"Subtotale            € {_fmt_amount(subtotal, True)}")
        lines.append(f"IVA 10%              € {_fmt_amount(tax, True)}")
        lines.append(f"TOTALE               € {_fmt_amount(total, True)}")
        lines.append("Pagamento: " + ("CONTANTI" if payment == "cash" else "CARTA"))
        lines.append("Grazie e arrivederci!")
    else:
        lines.append(f"Subtotal             € {_fmt_amount(subtotal, False)}")
        lines.append(f"Tax 10%              € {_fmt_amount(tax, False)}")
        lines.append(f"TOTAL                € {_fmt_amount(total, False)}")
        lines.append("Payment: " + ("CASH" if payment == "cash" else "CARD"))
        lines.append("Thank you!")

    ground_truth = {
        "merchant_name": name,
        "merchant_address": address,
        "date": date_iso,
        "time": time_printed,
        "currency": "EUR",
        "items": items,
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
        "payment_method": payment,
    }
    return "\n".join(lines), ground_truth


def generate_dataset(n: int, seed: int = 42) -> list[tuple[str, dict[str, Any]]]:
    rng = random.Random(seed)
    return [generate_receipt(rng) for _ in range(n)]
