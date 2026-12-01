"""Консольна утиліта для аналізу запису CVE з NVD API або локального JSON."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import requests

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")


def load_response(path: str | Path) -> Any:
    """Прочитати UTF-8 JSON-файл із локальною відповіддю NVD."""
    path_str = str(path)
    if not path_str.strip():
        raise OSError("Шлях до вхідного файлу не може бути порожнім.")
    content = Path(path).read_text(encoding="utf-8")
    return json.loads(content)


def _validate_cve_arg(value: str) -> str:
    """Перевірити формат ідентифікатора CVE для argparse."""
    if not CVE_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError(
            "Некоректний ідентифікатор CVE. Очікується формат CVE-YYYY-NNNN (наприклад, CVE-2021-44228)."
        )
    return value


def _build_parser() -> argparse.ArgumentParser:
    """Створити парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        description="Перегляд та оцінка запису CVE з NVD API 2.0 або локального JSON-файлу."
    )
    parser.add_argument(
        "--cve",
        required=True,
        type=_validate_cve_arg,
        help="Ідентифікатор уразливості у форматі CVE-YYYY-NNNN.",
    )
    parser.add_argument(
        "--input",
        default=None,
        help="Необов'язковий шлях до локального UTF-8 JSON-файлу з відповіддю NVD.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входу CLI; повертає код завершення (0, 1 або 2)."""
    try:
        variant = analysis.validate_variant(VARIANT_NUMBER)
    except ValueError as err:
        print(f"Помилка конфігурації варіанта: {err}", file=sys.stderr)
        return 2

    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        if args.input is not None:
            payload = load_response(args.input)
        else:
            payload = api_client.fetch_response(args.cve)

        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, variant)
    except (requests.exceptions.JSONDecodeError, json.JSONDecodeError):
        print("Помилка розбору JSON: некоректний формат відповіді.", file=sys.stderr)
        return 1
    except requests.exceptions.HTTPError as err:
        status_code = (
            err.response.status_code if err.response is not None else "невідомий"
        )
        print(
            f"Помилка HTTP-відповіді NVD API (статус {status_code}).", file=sys.stderr
        )
        return 1
    except api_client.UnexpectedStatusError as err:
        print(
            f"Неочікуваний HTTP-статус відповіді NVD API: {err.status_code}.",
            file=sys.stderr,
        )
        return 1
    except requests.exceptions.Timeout:
        print("Помилка мережі: перевищено таймаут очікування NVD API.", file=sys.stderr)
        return 1
    except requests.exceptions.ConnectionError:
        print("Помилка з'єднання: не вдалося підключитися до NVD API.", file=sys.stderr)
        return 1
    except requests.exceptions.RequestException:
        print("Помилка виконання мережевого запиту до NVD API.", file=sys.stderr)
        return 1
    except (OSError, UnicodeDecodeError):
        print("Помилка читання локального JSON-файлу.", file=sys.stderr)
        return 1
    except ValueError as err:
        print(f"Помилка структури або валідації даних: {err}", file=sys.stderr)
        return 1

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
