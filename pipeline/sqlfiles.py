from pipeline.paths import SQL_DIR


def read_sql(*parts: str) -> str:
    """Reads a SQL-fil, Example: read_sql('gold', 'dim_date') -> sql/gold/dim_date.sql."""
    *folders, name = parts
    return SQL_DIR.joinpath(*folders, f"{name}.sql").read_text(encoding="utf-8")