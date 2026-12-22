from pipeline.paths import SQL_DIR


def read_sql(*parts: str) -> str:
    """Läser en SQL-fil, t.ex. read_sql('gold', 'dim_date') -> sql/gold/dim_date.sql."""
    *folders, name = parts
    return SQL_DIR.joinpath(*folders, f"{name}.sql").read_text(encoding="utf-8")