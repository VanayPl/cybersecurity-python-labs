"""Модуль очищення даних, групового зведення та статистичного аналізу."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import pearsonr

from labs.lab05.parsing import RAW_COLUMNS
from shared.student import VARIANT_NUMBER

DEFAULT_THRESHOLD = 400
VALID_GROUPS = frozenset({"group-1", "group-2", "group-3", "group-4"})
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REJECTED_COLUMNS = [*RAW_COLUMNS, "reason"]
GROUP_SUMMARY_COLUMNS = [
    "group",
    "rows",
    "known_y",
    "missing_y",
    "mean_y",
    "median_y",
    "above_count",
]


class CalculationError(RuntimeError):
    """Помилка числових обчислень (NaN або нескінченність)."""


class EmptyCleanDataError(ValueError):
    """Помилка відсутності придатних рядків після очищення."""


@dataclass(frozen=True)
class AnalysisResult:
    """Результат повного аналізу первинних записів."""

    clean_df: pd.DataFrame
    rejected_df: pd.DataFrame
    group_summary_df: pd.DataFrame
    summary: dict[str, Any]


def _parse_non_negative_number(raw_value: Any) -> float | None:
    """Перетворити рядок на скінченне невід'ємне число або повернути None."""
    text = str(raw_value).strip().replace(",", ".")
    if not text:
        return None
    numeric = pd.to_numeric(text, errors="coerce")
    if pd.isna(numeric):
        return None
    value = float(numeric)
    if not math.isfinite(value) or value < 0:
        return None
    return value


def _is_valid_calendar_date(raw_date: Any) -> bool:
    """Перевірити, чи є рядок реальною календарною датою у форматі YYYY-MM-DD."""
    text = str(raw_date).strip()
    if not DATE_PATTERN.fullmatch(text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def clean_records(
    raw_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Очистити первинні записи, відхилити непридатні та видалити дублікати за record_id."""
    valid_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []

    for row in raw_df.to_dict(orient="records"):
        record_id = str(row.get("record_id", "")).strip()
        observed_at = str(row.get("observed_at", "")).strip()
        group = str(row.get("group", "")).strip()
        x_raw = str(row.get("x", "")).strip()
        y_raw = str(row.get("y", "")).strip()

        reason: str | None = None
        x_num: float | None = None
        y_num: float | None = np.nan

        if not record_id:
            reason = "Порожній або відсутній ідентифікатор record_id"
        elif not _is_valid_calendar_date(observed_at):
            reason = f"Некоректна дата observed_at: '{observed_at}'"
        elif group not in VALID_GROUPS:
            reason = f"Неприпустиме значення group: '{group}'"
        else:
            x_num = _parse_non_negative_number(x_raw)
            if x_num is None:
                reason = f"Некоректне значення x: '{x_raw}'"
            elif y_raw in ("", "—"):
                y_num = np.nan
            else:
                parsed_y = _parse_non_negative_number(y_raw)
                if parsed_y is None:
                    reason = f"Некоректне значення y: '{y_raw}'"
                else:
                    y_num = parsed_y

        if reason is not None:
            rejected_rows.append(
                {
                    "source_file": row.get("source_file", ""),
                    "card_index": row.get("card_index", ""),
                    "record_id": row.get("record_id", ""),
                    "observed_at": row.get("observed_at", ""),
                    "group": row.get("group", ""),
                    "x": row.get("x", ""),
                    "y": row.get("y", ""),
                    "reason": reason,
                }
            )
            continue

        valid_rows.append(
            {
                "source_file": row["source_file"],
                "card_index": int(row["card_index"]),
                "record_id": record_id,
                "observed_at": observed_at,
                "group": group,
                "x": float(x_num),
                "y": float(y_num) if not pd.isna(y_num) else np.nan,
            }
        )

    rejected_df = pd.DataFrame(rejected_rows, columns=REJECTED_COLUMNS)

    if valid_rows:
        valid_df = pd.DataFrame(valid_rows, columns=RAW_COLUMNS)
        valid_df["observed_at"] = pd.to_datetime(
            valid_df["observed_at"], format="%Y-%m-%d"
        )
        valid_df["x"] = valid_df["x"].astype(float)
        valid_df["y"] = valid_df["y"].astype(float)
        clean_df = valid_df.drop_duplicates(
            subset=["record_id"], keep="first"
        ).reset_index(drop=True)
        duplicate_count = len(valid_df) - len(clean_df)
    else:
        clean_df = pd.DataFrame(columns=RAW_COLUMNS)
        duplicate_count = 0

    quality = {
        "raw_count": len(raw_df),
        "rejected_count": len(rejected_df),
        "duplicate_count": int(duplicate_count),
        "clean_count": len(clean_df),
        "missing_y_count": int(clean_df["y"].isna().sum()) if len(clean_df) > 0 else 0,
    }
    return clean_df, rejected_df, quality


def build_group_summary(clean_df: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Побудувати групове зведення за group, відсортоване за зростанням."""
    if clean_df.empty:
        return pd.DataFrame(columns=GROUP_SUMMARY_COLUMNS)

    rows: list[dict[str, Any]] = []
    for group_name, group_df in clean_df.groupby("group", sort=True):
        total_rows = len(group_df)
        known_series = group_df["y"].dropna()
        known_count = len(known_series)
        missing_count = total_rows - known_count

        if known_count > 0:
            mean_val: float | None = float(known_series.mean())
            median_val: float | None = float(known_series.median())
            above_count = int((known_series >= threshold).sum())
        else:
            mean_val = np.nan
            median_val = np.nan
            above_count = 0

        rows.append(
            {
                "group": str(group_name),
                "rows": total_rows,
                "known_y": known_count,
                "missing_y": missing_count,
                "mean_y": mean_val,
                "median_y": median_val,
                "above_count": above_count,
            }
        )

    return pd.DataFrame(rows, columns=GROUP_SUMMARY_COLUMNS)


def compute_numpy_summary(clean_df: pd.DataFrame) -> dict[str, float | None]:
    """Обчислити середнє та стандартне відхилення (ddof=0) для відомих y через NumPy."""
    y_known = clean_df["y"].dropna().to_numpy(dtype=float)
    if len(y_known) == 0:
        return {"mean_y": None, "std_y": None}

    if not np.isfinite(y_known).all():
        raise CalculationError("Виявлено нескінченні або NaN значення у стовпці y.")

    mean_y = float(np.mean(y_known))
    std_y = float(np.std(y_known, ddof=0))
    if not (math.isfinite(mean_y) and math.isfinite(std_y)):
        raise CalculationError(
            "Помилка обчислення середнього або стандартного відхилення."
        )

    return {"mean_y": mean_y, "std_y": std_y}


def compute_pearson_correlation(df: pd.DataFrame) -> dict[str, Any]:
    """Обчислити коефіцієнт кореляції Пірсона для повних пар (x, y)."""
    mask = df["x"].notna() & df["y"].notna()
    pairs = int(mask.sum())
    if pairs < 3:
        return {"pairs": pairs, "r": None, "status": "insufficient_data"}

    x_vals = df.loc[mask, "x"].to_numpy(dtype=float)
    y_vals = df.loc[mask, "y"].to_numpy(dtype=float)

    if np.ptp(x_vals) == 0 or np.ptp(y_vals) == 0:
        return {"pairs": pairs, "r": None, "status": "constant_input"}

    result = pearsonr(x_vals, y_vals)
    r_value = float(result.statistic)
    if not math.isfinite(r_value):
        raise CalculationError(
            "Бібліотека SciPy повернула нескінченне або NaN значення кореляції."
        )

    return {"pairs": pairs, "r": r_value, "status": "ok"}


def analyze_records(
    raw_df: pd.DataFrame,
    variant: int = VARIANT_NUMBER,
    threshold: float = DEFAULT_THRESHOLD,
) -> AnalysisResult:
    """Виконати повний цикл очищення, групового зведення, NumPy-аналізу та кореляції."""
    clean_df, rejected_df, quality = clean_records(raw_df)
    if quality["clean_count"] == 0:
        raise EmptyCleanDataError(
            "Після очищення не залишилося жодного придатного рядка."
        )

    group_summary_df = build_group_summary(clean_df, threshold)
    numpy_summary = compute_numpy_summary(clean_df)

    overall_corr = compute_pearson_correlation(clean_df)
    by_group_corr: dict[str, dict[str, Any]] = {}
    for group_name, group_df in clean_df.groupby("group", sort=True):
        by_group_corr[str(group_name)] = compute_pearson_correlation(group_df)

    summary: dict[str, Any] = {
        "variant": int(variant),
        "threshold": int(threshold)
        if float(threshold).is_integer()
        else float(threshold),
        "quality": quality,
        "numpy_summary": numpy_summary,
        "correlation": {
            "overall": overall_corr,
            "by_group": by_group_corr,
        },
    }

    return AnalysisResult(
        clean_df=clean_df,
        rejected_df=rejected_df,
        group_summary_df=group_summary_df,
        summary=summary,
    )
