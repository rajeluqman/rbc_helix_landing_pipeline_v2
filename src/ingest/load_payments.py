"""Bronze ingest for payments.jsonl — flatten nested JSON to columns, defer typing."""
import json

import pandas as pd

from src.config import PAYMENTS_RAW


def load_payments_raw(path=None) -> pd.DataFrame:
    records = []
    with open(path or PAYMENTS_RAW, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    # sep="_" flattens payment_method.details.last_four -> payment_method_details_last_four
    return pd.json_normalize(records, sep="_")
