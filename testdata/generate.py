from faker import Faker
import io
import zipfile
from openpyxl import Workbook
import random
from datetime import datetime, timedelta
from pipeline.bronze.sources import Source, zip_source
import json
import csv
from pathlib import Path


COUNTRIES = ["Sweden", "Norway", "Denmark", "Finland"]

# Source column names for each standard field.
# This is the ground truth: the correct mapping is known by construction.
WEBSHOP_PROFILE = {
    "invoice_id": "Order No",
    "product_code": "sku_code",
    "product_name": "Prod. Name",
    "quantity": "qty",
    "order_timestamp": "Order Date",
    "unit_price": "price_each",
    "customer_id": "Kund-ID",
    "country": "Land",
}
# Update to run a randomized test
WEBSHOP_EXTRAS = {
    "Discount": lambda rng: rng.choice([0.0, 0.0, 0.0, 0.05, 0.1]),
    "gift_wrap": lambda rng: rng.random() < 0.1,
    "internal_note": lambda rng: rng.choice([None, None, None, "check stock", "vip"]),
}

def generate_customers(n: int, seed: int = 42) -> list[dict]:
    """Generates n synthetic customers. The same seed always produces the same data."""
    Faker.seed(seed)
    fake = Faker("sv_SE")
    return [
        {
            "customer_id": 10000 + i,
            "name": fake.name(),
            "email": fake.email(),
            "city": fake.city(),
        }
        for i in range(n)
    ]

#Update to include randomized testing.
def generate_orders(n, customers, products, seed=42, start=datetime(2024, 1, 1), span_days=365,
                    lines_per_order=(1, 1)):
    rng = random.Random(seed)

    lo, hi = lines_per_order
    rows, order_no = [], 0
    while len(rows) < n:
        cust = rng.choice(customers)
        when = start + timedelta(minutes=rng.randint(0, 60 * 24 * span_days))
        country = rng.choice(COUNTRIES)
        for _ in range(min(rng.randint(lo, hi), n - len(rows))):
            prod = rng.choice(products)
            rows.append({
                "invoice_id": 700000 + order_no, "product_code": prod["code"], "product_name": prod["name"],
                "quantity": rng.randint(1, 12), "order_timestamp": when, "unit_price": prod["price"],
                "customer_id": cust["customer_id"], "country": country,
            })
        order_no += 1
    return rows

#okey this one is somewhat beyond me, I wanted to create a faker profile, so I have some additional things to test against
#asked AI to help after updating it about the project and some variables.

#altho I do understand what it is doing, I would probably not have been able to write it alone.
def make_source(rows, profile,
                extras, seed=42, null_rate=0.02,
                dup_rate=0.01,
                prefixed_id_every=50,
                transforms=None):

    rng = random.Random(seed)
    transforms = transforms or {}
    out = []
    for i, row in enumerate(rows):
        new = {profile[k]: transforms.get(k, lambda v: v)(v) for k, v in row.items()}
        if prefixed_id_every and i % prefixed_id_every == 0:
            new[profile["invoice_id"]] = f"W{new[profile['invoice_id']]}"
        for field in ("product_name", "customer_id"):
            if rng.random() < null_rate:
                new[profile[field]] = None
        for name, make_value in extras.items():
            new[name] = make_value(rng)
        out.append(new)

    n_dups = int(len(out) * dup_rate)
    out.extend(dict(rng.choice(out)) for _ in range(n_dups))

    columns = list(out[0].keys())
    rng.shuffle(columns)
    out = [{c: row[c] for c in columns} for row in out]

    truth = {src: field for field, src in profile.items()}
    truth.update({c: None for c in extras})
    return out, truth


# ---------- förpackning: rader -> fil i ett visst format ----------


#writes a list of xlsx-fil,
#these are used to fake data to make sure faker can create zip files and so on.

def to_xlsx_bytes(rows: list[dict]) -> bytes:
    wb = Workbook()
    ws =wb.active
    ws.append(list(rows[0].keys()))
    for row in rows:
        ws.append(list(row.values()))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()

def to_csv_bytes(rows, delimiter=",", encoding="utf-8"):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, delimiter=delimiter)
    writer.writerow(rows[0].keys())
    for row in rows:
        writer.writerow(["" if v is None else v for v in row.values()])
    return buf.getvalue().encode(encoding)

def to_json_bytes(records):
    """Wraps a list of potentially nested objects in {'orders': [...]}, as many APIs do."""
    return json.dumps({"orders": records}, ensure_ascii=False).encode("utf-8")


PACKERS = {".xlsx": to_xlsx_bytes, ".csv": to_csv_bytes, ".json": to_json_bytes}

def pack_zip(inner_filename: str, content:bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(inner_filename, content)
    return buf.getvalue()


def build_delivery(rows, inner_filename):
    """Creates a ZIP delivery. The file format is determined by its extension."""
    return pack_zip(inner_filename, PACKERS[Path(inner_filename).suffix.lower()](rows))

def generated_source(name: str, rows, inner_filename: str = "export.xlsx") -> Source:
    """A generated delivery that follows the same pipeline as a real download."""
    filename = f"{name}_{inner_filename}"
    return zip_source(name, filename, lambda: build_delivery(rows, filename))