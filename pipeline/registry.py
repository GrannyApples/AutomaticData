import re
import yaml
from pipeline.paths import SCHEMA_DIR


SCHEMA_PATH = SCHEMA_DIR / "registry.yaml"


def load_schema() -> dict:
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))["fields"]


def norm_name(name: str) -> str:
    """Example:
    'Customer ID' and 'customer_id' becomes 'customerid'."""
    return re.sub(r"[^a-z0-9]", "", name.lower())