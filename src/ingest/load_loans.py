"""Bronze ingest for loans.csv — load everything as string, defer typing to clean."""
import pandas as pd

from src.config import LOANS_RAW


def load_loans_raw(path=None) -> pd.DataFrame:
    # dtype=str: never let pandas guess types on a messy source — every cast is explicit in clean.
    return pd.read_csv(path or LOANS_RAW, dtype=str)
