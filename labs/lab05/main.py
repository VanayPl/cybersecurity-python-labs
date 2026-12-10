"""Консольна програма для перетворення двох HTML-сторінок на аналітичний звіт."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from labs.lab05.analysis import (
    DEFAULT_THRESHOLD,
    CalculationError,
    EmptyCleanDataError,
    analyze_records,
)
from labs.lab05.parsing import PageStructureError, load_html_pages
from shared.student import VARIANT_NUMBER


def _build_parser() -> argparse.ArgumentParser:
    """Створити парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        description="Парсинг HTML-сторінок та формування аналітичного звіту (лаб. робота №5)."
    )
    parser.add_argument(
        "--input-dir",
        required=True,
        help="Каталог із вхідними файлами page_1.html та page_2.html.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Новий або порожній каталог для збереження результатів.",
    )
    return parser


def _validate_output_dir(output_dir: Path) -> None:
    """Перевірити, що вихідний каталог не існує або є порожнім."""
    if output_dir.exists():
        if not output_dir.is_dir():
            raise OSError(f"Шлях '{output_dir}' існує і не є каталогом.")
        if any(output_dir.iterdir()):
            raise FileExistsError(
                f"Цільовий каталог '{output_dir}' не порожній. "
                "Перезапис попередніх результатів заборонено."
            )


def _write_outputs(
    output_dir: Path,
    clean_df,
    rejected_df,
    group_summary_df,
    summary: dict,
) -> None:
    """Записати всі чотири вихідні файли у кодуванні UTF-8."""
    output_dir.mkdir(parents=True, exist_ok=True)

    clean_path = output_dir / "clean.csv"
    rejected_path = output_dir / "rejected.csv"
    group_summary_path = output_dir / "group_summary.csv"
    summary_path = output_dir / "summary.json"

    clean_df.to_csv(clean_path, index=False, encoding="utf-8", date_format="%Y-%m-%d")
    rejected_df.to_csv(rejected_path, index=False, encoding="utf-8")
    group_summary_df.to_csv(group_summary_path, index=False, encoding="utf-8")
    summary_text = json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False)
    summary_path.write_text(summary_text + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входу програми; повертає код завершення."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    input_dir = Path(args.input_dir)
    output_dir = Path(args.output_dir)

    try:
        if not input_dir.is_dir():
            raise FileNotFoundError(f"Вхідний каталог '{input_dir}' не існує.")

        _validate_output_dir(output_dir)
        raw_df = load_html_pages(input_dir)
        result = analyze_records(
            raw_df,
            variant=VARIANT_NUMBER,
            threshold=DEFAULT_THRESHOLD,
        )
    except (
        FileNotFoundError,
        FileExistsError,
        UnicodeDecodeError,
        PageStructureError,
        EmptyCleanDataError,
        CalculationError,
        OSError,
        ValueError,
    ) as exc:
        print(f"Помилка: {exc}", file=sys.stderr)
        return 1

    try:
        _write_outputs(
            output_dir,
            result.clean_df,
            result.rejected_df,
            result.group_summary_df,
            result.summary,
        )
    except OSError as exc:
        print(
            f"Помилка запису вихідних файлів до '{output_dir}' (результат неповний): {exc}",
            file=sys.stderr,
        )
        return 1

    print(f"Успішно сформовано звіт у каталозі '{output_dir}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
