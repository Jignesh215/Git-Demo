"""Markdown helpers for the reports (no external dependency)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def md(df: pd.DataFrame, floatfmt: str = "{:.3f}") -> str:
    """DataFrame -> GitHub markdown table."""
    df = df.reset_index(drop=df.index.name is None and not isinstance(df.index, pd.MultiIndex))
    cols = [str(c) for c in df.columns]

    def fmt(v):
        if isinstance(v, (float, np.floating)):
            return "" if np.isnan(v) else floatfmt.format(v)
        if isinstance(v, pd.Timestamp):
            return v.strftime("%Y-%m-%d")
        return str(v)

    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(fmt(v) for v in row) + " |")
    return "\n".join(lines)
