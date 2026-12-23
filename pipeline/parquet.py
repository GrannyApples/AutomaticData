import io
import pandas as pd


def dataframe_to_parquet_bytes(df: pd.DataFrame, compression: str = "zstd") -> bytes:
    """Writes a dataframe to a parquet file in memory and returns as bytes"""
    buf = io.BytesIO()
    df.to_parquet(buf, engine="pyarrow", compression=compression, index=False)
    return buf.getvalue()