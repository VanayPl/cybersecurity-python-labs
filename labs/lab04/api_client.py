"""Клієнт NVD CVE API 2.0 для отримання даних про вразливість."""

from __future__ import annotations

import os
from typing import Any

import requests

NVD_API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
REQUEST_TIMEOUT: tuple[float, int] = (3.05, 10)


class UnexpectedStatusError(Exception):
    """Помилка неочікуваного HTTP-статусу відповіді (відмінного від 200)."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"Неочікуваний HTTP-статус відповіді: {status_code}")


def build_headers() -> dict[str, str]:
    """Сформувати HTTP-заголовки для запиту до NVD API.

    Читає змінну середовища ``NVD_API_KEY`` під час виклику функції.
    Якщо значення відсутнє, порожнє або складається лише з пробілів,
    заголовок ``apiKey`` не додається.
    """
    headers: dict[str, str] = {"Accept": "application/json"}
    raw_key = os.getenv("NVD_API_KEY")
    if raw_key is not None:
        cleaned_key = raw_key.strip()
        if cleaned_key:
            headers["apiKey"] = cleaned_key
    return headers


def fetch_response(cve_id: str) -> Any:
    """Виконати один GET-запит до NVD CVE API 2.0 за ідентифікатором CVE."""
    response = requests.get(
        NVD_API_URL,
        params={"cveId": cve_id},
        headers=build_headers(),
        timeout=REQUEST_TIMEOUT,
        allow_redirects=False,
    )
    response.raise_for_status()
    if response.status_code != 200:
        raise UnexpectedStatusError(response.status_code)
    return response.json()
