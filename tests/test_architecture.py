import ast
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent.parent / "pipeline"

# Ett lager får bara bero på lager under sig. Delade moduler får inte bero på något lager.
FORBIDDEN = {
    "bronze": ["pipeline.silver", "pipeline.gold"],
    "silver": ["pipeline.gold"],
}
SHARED = ["paths.py", "registry.py", "parquet.py", "sqlfiles.py"]
LAYERS = ["pipeline.bronze", "pipeline.silver", "pipeline.gold"]


def imported_modules(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module


def violations(files, forbidden):
    return [
        f"{f.relative_to(PIPELINE)} importerar {module}"
        for f in files
        for module in imported_modules(f)
        if any(module == p or module.startswith(p + ".") for p in forbidden)
    ]


def test_layers_only_depend_downwards():
    problems = []
    for layer, forbidden in FORBIDDEN.items():
        problems += violations((PIPELINE / layer).rglob("*.py"), forbidden)
    assert not problems, problems


def test_shared_modules_do_not_depend_on_any_layer():
    assert not violations([PIPELINE / name for name in SHARED], LAYERS)