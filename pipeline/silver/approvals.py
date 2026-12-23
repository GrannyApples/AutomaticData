import json
from pathlib import Path
from datetime import datetime, timezone
from pipeline.paths import SCHEMA_DIR

from pipeline.registry import load_schema, norm_name

APPROVALS_PATH = SCHEMA_DIR / "approvals.json"


def load_approvals(path: Path = APPROVALS_PATH) -> dict:
    """Läser granskningsbesluten. Saknas filen eller är den tom är minnet tomt."""
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"{path.name} är inte giltig JSON ({e}). Rätta filen eller ta bort den.") from e


def _save(approvals: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(approvals, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8"
    )


def _decide(column: str, target: str, source, path: Path, approved: bool) -> None:
    if target not in load_schema():
        raise ValueError(f"'{target}' finns inte i standardschemat")
    key = norm_name(column)
    if not key:
        raise ValueError(f"'{target}' kolumnamnet innehåler inga bokstäver eller siffror")

    approvals = load_approvals(path)

    aliases = approvals.setdefault(target, {"aliases":{}})["aliases"]
    alias = aliases.setdefault(key, {"column": column, "approved": approved, "sources": []})

    alias["approved"] = approved
    if source and source not in alias["sources"]:
        alias["sources"].append(source)

    alias["decided_at"] = datetime.now(timezone.utc).isoformat()
    _save(approvals, path)


def approve(column: str, target: str, source: str | None = None, path: Path = APPROVALS_PATH) -> None:
    """Godkänner att kolumnnamnet betyder standardfältet. Mappas exakt nästa gång."""
    _decide(column, target, source, path, approved=True)


def reject(column: str, target: str, source: str | None = None, path: Path = APPROVALS_PATH) -> None:
    """Avvisar ett förslag. Samma par föreslås inte igen, andra fält kan fortfarande föreslås."""
    _decide(column, target, source, path, approved=False)