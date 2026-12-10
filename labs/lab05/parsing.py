"""Модуль синтаксичного аналізу HTML-сторінок вимірювань."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from bs4 import BeautifulSoup

RAW_COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]


class PageStructureError(ValueError):
    """Помилка структури HTML-сторінки (відсутній контейнер або картки)."""


def parse_page(html: str, source_file: str) -> list[dict[str, Any]]:
    """Розібрати HTML-текст однієї сторінки та повернути список первинних записів.

    Функція не читає файли з диска і не виконує числового аналізу.
    """
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one("main#measurements")
    if container is None:
        raise PageStructureError(
            f"На сторінці '{source_file}' відсутній контейнер 'main#measurements'."
        )

    cards = container.select("article.measurement")
    if not cards:
        raise PageStructureError(
            f"На сторінці '{source_file}' у контейнері 'main#measurements' "
            "відсутні картки 'article.measurement'."
        )

    records: list[dict[str, Any]] = []
    for index, card in enumerate(cards, start=1):
        raw_id = card.get("data-id")
        record_id = raw_id.strip() if isinstance(raw_id, str) else ""

        time_el = card.select_one("time")
        raw_date = time_el.get("datetime") if time_el is not None else None
        observed_at = raw_date.strip() if isinstance(raw_date, str) else ""

        group_el = card.select_one(".group")
        group = group_el.get_text(" ", strip=True) if group_el is not None else ""

        x_el = card.select_one(".x")
        x_val = x_el.get_text(" ", strip=True) if x_el is not None else ""

        y_el = card.select_one(".y")
        y_val = y_el.get_text(" ", strip=True) if y_el is not None else ""

        records.append(
            {
                "source_file": source_file,
                "card_index": index,
                "record_id": record_id,
                "observed_at": observed_at,
                "group": group,
                "x": x_val,
                "y": y_val,
            }
        )

    return records


def load_html_pages(input_dir: Path) -> pd.DataFrame:
    """Прочитати page_1.html і page_2.html у UTF-8 та об'єднати записи в DataFrame."""
    all_records: list[dict[str, Any]] = []
    for filename in ("page_1.html", "page_2.html"):
        file_path = input_dir / filename
        if not file_path.is_file():
            raise FileNotFoundError(
                f"Не знайдено обов'язковий вхідний файл: '{file_path}'."
            )
        try:
            html_text = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise UnicodeDecodeError(
                exc.encoding,
                exc.object,
                exc.start,
                exc.end,
                f"Файл '{file_path}' не є коректним UTF-8.",
            ) from exc

        all_records.extend(parse_page(html_text, filename))

    return pd.DataFrame(all_records, columns=RAW_COLUMNS)
