import json
from pathlib import Path
from pathlib import Path
from datetime import datetime, timezone
from pipeline.paths import SCHEMA_DIR

from pipeline.silver import load_schema, norm_name

APPROVALS_PATH = SCHEMA_DIR / "approvals.json"


def load_approvals(path: Path = APPROVALS_PATH) -> dict:
    """Läser granskningsbesluten. Saknas filen är minnet tomt."""
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save(approvals: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(approvals, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8"
    )


def _decide(column: str, target: str, source, path: Path, approving: bool) -> None:
    if target not in load_schema():
        raise ValueError(f"'{target}' finns inte i standardschemat")
    approvals = load_approvals(path)
    rec = approvals.setdefault(
        norm_name(column), {"column": column, "approved": None, "rejected": []}
    )
    if approving:
        rec["approved"] = target
        if target in rec["rejected"]:
            rec["rejected"].remove(target)      # ett nytt beslut ersätter ett gammalt
    else:
        if rec["approved"] == target:
            rec["approved"] = None
        if target not in rec["rejected"]:
            rec["rejected"].append(target)
    rec["source"] = source
    rec["decided_at"] = datetime.now(timezone.utc).isoformat()
    _save(approvals, path)


def approve(column: str, target: str, source: str | None = None, path: Path = APPROVALS_PATH) -> None:
    """Godkänner att kolumnnamnet betyder standardfältet. Mappas exakt nästa gång."""
    _decide(column, target, source, path, approving=True)


def reject(column: str, target: str, source: str | None = None, path: Path = APPROVALS_PATH) -> None:
    """Avvisar ett förslag. Samma par föreslås inte igen, andra fält kan fortfarande föreslås."""
    _decide(column, target, source, path, approving=False)