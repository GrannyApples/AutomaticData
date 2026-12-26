import json
from pathlib import Path
from datetime import datetime, timezone
from pipeline.paths import SCHEMA_DIR

from pipeline.registry import load_schema, norm_name

APPROVALS_PATH = SCHEMA_DIR / "approvals.json"


def load_approvals(path: Path = APPROVALS_PATH) -> dict:
    """Read approvals. If file is missing or is empty = memory empty"""
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"{path.name} not allowed JSON ({e}). Correct the file or remove it") from e


def _save(approvals: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(approvals, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8"
    )


def _decide(column: str, target: str, source, path: Path, approved: bool, schema: dict | None = None) -> None:
    schema = load_schema() if schema is None else schema

    if target not in schema:
        raise ValueError(f"'{target}' does not exist in standardschema")
    key = norm_name(column)
    if not key:
        raise ValueError(f"'{target}' collumname contains no letters or numbers")

    approvals = load_approvals(path)

    aliases = approvals.setdefault(target, {"aliases":{}})["aliases"]
    alias = aliases.setdefault(key, {"column": column, "approved": approved, "sources": []})

    alias["approved"] = approved
    if source and source not in alias["sources"]:
        alias["sources"].append(source)

    alias["decided_at"] = datetime.now(timezone.utc).isoformat()
    _save(approvals, path)


def approve(column: str, target: str, source: str | None = None, path: Path = APPROVALS_PATH, schema: dict | None = None) -> None:
    """Approves a columname means the standardfield. Maps exactly the next time"""
    _decide(column, target, source, path, approved=True, schema=schema)


def reject(column: str, target: str, source: str | None = None, path: Path = APPROVALS_PATH, schema: dict | None = None) -> None:
    """Rejects a proposal. Same pair is not recommended again, other fields can be recommended"""
    _decide(column, target, source, path, approved=False, schema=schema)