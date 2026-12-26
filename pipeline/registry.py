import re
import yaml
from pipeline.paths import SCHEMA_DIR

DEFAULT_SETTINGS = {"suggest_threshold": 85}
SCHEMA_PATH = SCHEMA_DIR / "registry.yaml"

def _read() -> dict:
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8"))

def load_registry() -> dict:
    """Load the complete registry configuration."""
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(f"Registry not found: {SCHEMA_PATH}")

    return yaml.safe_load(
        SCHEMA_PATH.read_text(encoding="utf-8")
    ) or {}

def load_schema() -> dict:
    return _read()["fields"]

def load_settings() -> dict:
    """Settings from register. Standardvalues are used upon a missing value."""
    return {**DEFAULT_SETTINGS, **(_read().get("settings") or {})}

def norm_name(name: str) -> str:
    """Example:
    'Customer ID' and 'customer_id' becomes 'customerid'."""
    return re.sub(r"[^a-z0-9]", "", name.lower())