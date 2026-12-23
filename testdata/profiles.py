"""
Hållna (held-out) källprofiler byggda på riktiga plattformars exportformat. Kolumnnamnen kommer från
plattformarnas egen dokumentation, inte från oss, och facit (vad varje kolumn betyder) är skrivet
här INNAN matcharen körs. Justera inte profilerna efter att ha sett resultatet.
"""
import random
from datetime import datetime

from testdata.generate import generate_orders, make_source


def _pick(*values):
    return lambda rng: rng.choice(values)


# ---------- Shopify: orderexport som CSV (rubriker enligt Shopifys hjälpcenter) ----------
SHOPIFY_PROFILE = {
    "invoice_id": "Name",
    "product_code": "Lineitem SKU",
    "product_name": "Lineitem name",
    "quantity": "Lineitem quantity",
    "order_timestamp": "Created at",
    "unit_price": "Lineitem price",
    "customer_id": "Email",              # exporten har ingen kund-id, e-post är kundens identifierare
    "country": "Shipping Country",
}
SHOPIFY_EXTRAS = {
    "Phone": _pick(None, None, "+46701234567"),
    "Lineitem compare-at price": _pick(None, None, 39.9),
    "Lineitem requires shipping": _pick(True, True, False),
    "Lineitem taxable": _pick(True),
    "Lineitem fulfillment status": _pick("fulfilled", "pending"),
    "Lineitem discount": _pick(0.0, 0.0, 5.0),
    "Billing Name": _pick("Anna Svensson", "Erik Lind"),
    "Billing Street": _pick("Storgatan 1", "Parkvägen 12"),
    "Billing City": _pick("Stockholm", "Göteborg", "Malmö"),
    "Billing Zip": _pick("11122", "41101", "21111"),
    "Billing Province": _pick(None),
    "Billing Country": _pick("SE", "NO", "DK"),
    "Shipping Name": _pick("Anna Svensson", "Erik Lind"),
    "Shipping Street": _pick("Storgatan 1", "Parkvägen 12"),
    "Shipping City": _pick("Stockholm", "Göteborg", "Malmö"),
    "Shipping Zip": _pick("11122", "41101", "21111"),
    "Shipping Province": _pick(None),
    "Shipping Phone": _pick(None, "+46709876543"),
    "Discount Amount": _pick(0.0, 0.0, 10.0),
    "Shipping Method": _pick("Standard", "Express"),
    "Notes": _pick(None, None, "Leave at door"),
    "Canceled at": _pick(None, None, None, "2011-02-01 10:00:00 +0000"),
    "Payment References": _pick("pay_001", "pay_002"),
    "Refunded Amount": _pick(0.0, 0.0, 12.5),
    "Vendor": _pick("Acme", "Globex"),
    "Source": _pick("web", "pos"),
    "Payment ID": _pick("c1001.1", "c1002.1"),
    "Payment terms": _pick(None),
    "Next payment due at": _pick(None),
}
SHOPIFY_TRANSFORMS = {
    "invoice_id": lambda v: f"#{v}",
    "customer_id": lambda v: f"customer{v}@example.com",
    "order_timestamp": lambda v: v.strftime("%Y-%m-%d %H:%M:%S +0000"),
}


def shopify_source(n_lines=1500, customers=None, products=None, start=datetime(2010, 12, 1), seed=11):
    rows = generate_orders(n_lines, customers, products, seed=seed, start=start, span_days=365,
                           lines_per_order=(1, 4))
    out, truth = make_source(rows, SHOPIFY_PROFILE, SHOPIFY_EXTRAS, seed=seed, prefixed_id_every=0,
                             transforms=SHOPIFY_TRANSFORMS)
    truth["Billing Country"] = "country"          # lika rimlig som Shipping Country, båda räknas som rätt
    return out, truth


# ---------- Square: Orders API som JSON (nästlade ordrar med line_items) ----------
SQUARE_TRUTH = {
    "id": "invoice_id",
    "location_id": None,
    "created_at": "order_timestamp",
    "state": None,
    "customer_id": "customer_id",
    "source": None,
    "net_amount_due_money.amount": None,
    "net_amount_due_money.currency": None,
    "line_items.uid": None,
    "line_items.catalog_object_id": "product_code",
    "line_items.quantity": "quantity",
    "line_items.name": "product_name",
    "line_items.variation_name": None,
    "line_items.base_price_money.amount": "unit_price",     # obs: i minsta valutaenhet (cent)
    "line_items.base_price_money.currency": None,
    "line_items.gross_sales_money.amount": None,            # rad-summa, inte styckpris
    "line_items.gross_sales_money.currency": None,
}


def build_square_orders(rows, seed=5):
    """Grupperar rena orderrader till nästlade ordrar i Square Orders API:s form."""
    rng = random.Random(seed)
    by_order = {}
    for row in rows:
        by_order.setdefault(row["invoice_id"], []).append(row)
    orders = []
    for invoice_id, lines in by_order.items():
        first = lines[0]
        orders.append({
            "id": f"ORD{invoice_id:08d}",
            "location_id": rng.choice(["L1A2B3", "L4C5D6"]),
            "created_at": first["order_timestamp"].strftime("%Y-%m-%dT%H:%M:%SZ"),
            "state": "COMPLETED",
            "customer_id": f"CUS{first['customer_id']}",
            "source": {},
            "line_items": [{
                "uid": f"{invoice_id}-{i}",
                "catalog_object_id": line["product_code"],
                "quantity": str(line["quantity"]),             # Square skickar antal som text
                "name": line["product_name"],
                "variation_name": "Regular",
                "base_price_money": {"amount": round(line["unit_price"] * 100), "currency": "USD"},
                "gross_sales_money": {"amount": round(line["unit_price"] * 100 * line["quantity"]), "currency": "USD"},
            } for i, line in enumerate(lines)],
            "net_amount_due_money": {"amount": 0, "currency": "USD"},
        })
    return orders


def square_source(n_lines=1500, customers=None, products=None, start=datetime(2010, 12, 1), seed=5):
    rows = generate_orders(n_lines, customers, products, seed=seed, start=start, span_days=365,
                           lines_per_order=(1, 4))
    return build_square_orders(rows, seed=seed), dict(SQUARE_TRUTH)