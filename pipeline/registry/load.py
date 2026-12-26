"""Reading the registry file and its settings. Nothing else lives here."""
import re

import yaml

from pipeline.paths import SCHEMA_DIR

DEFAULT_SETTINGS = {"suggest_threshold": 85}
SCHEMA_PATH = SCHEMA_DIR / "registry.yaml"


def load_registry() -> dict:
    """The complete registry configuration."""
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(f"Registry not found: {SCHEMA_PATH}")
    return yaml.safe_load(SCHEMA_PATH.read_text(encoding="utf-8")) or {}


_read = load_registry  # kept for older imports


def load_settings() -> dict:
    """Settings from the registry. Defaults are used for missing values."""
    return {**DEFAULT_SETTINGS, **(load_registry().get("settings") or {})}


def norm_name(name: str) -> str:
    """'Customer ID' and 'customer_id' both become 'customerid'."""
    return re.sub(r"[^a-z0-9]", "", name.lower())