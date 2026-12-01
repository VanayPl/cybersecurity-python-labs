"""Тести HTTP-клієнта NVD API (api_client.py)."""

from __future__ import annotations

from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client


def test_build_headers_without_key() -> None:
    """За відсутності NVD_API_KEY повертається лише Accept."""
    assert api_client.build_headers() == {"Accept": "application/json"}


@pytest.mark.parametrize("empty_value", ["", "   ", "\t\n"])
def test_build_headers_ignores_blank_key(
    monkeypatch: pytest.MonkeyPatch,
    empty_value: str,
) -> None:
    """Порожній або пробільний ключ не додається до заголовків."""
    monkeypatch.setenv("NVD_API_KEY", empty_value)
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_build_headers_with_fake_key_strips_whitespace(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Непорожній ключ очищається від крайніх пробілів і передається в apiKey."""
    monkeypatch.setenv("NVD_API_KEY", "  fake-test-key-123  ")
    assert api_client.build_headers() == {
        "Accept": "application/json",
        "apiKey": "fake-test-key-123",
    }


def test_fetch_uses_expected_request_without_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Успішний запит передає правильні URL, params, headers, timeout і allow_redirects."""
    payload = {"startIndex": 0, "totalResults": 0, "vulnerabilities": []}
    response = Mock(spec=requests.Response)
    response.status_code = 200
    response.headers = {"Content-Type": "application/json; charset=utf-8"}
    response.json.return_value = payload

    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    assert api_client.fetch_response("CVE-2099-10001") == payload
    fake_get.assert_called_once_with(
        "https://services.nvd.nist.gov/rest/json/cves/2.0",
        params={"cveId": "CVE-2099-10001"},
        headers={"Accept": "application/json"},
        timeout=(3.05, 10),
        allow_redirects=False,
    )
    response.raise_for_status.assert_called_once_with()


def test_fetch_passes_fake_api_key_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Якщо NVD_API_KEY задано, клієнт передає заголовок apiKey."""
    monkeypatch.setenv("NVD_API_KEY", "fake-key-abc")
    payload = {"vulnerabilities": []}
    response = Mock(spec=requests.Response)
    response.status_code = 200
    response.json.return_value = payload

    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    assert api_client.fetch_response("CVE-2021-44228") == payload
    fake_get.assert_called_once_with(
        "https://services.nvd.nist.gov/rest/json/cves/2.0",
        params={"cveId": "CVE-2021-44228"},
        headers={"Accept": "application/json", "apiKey": "fake-key-abc"},
        timeout=(3.05, 10),
        allow_redirects=False,
    )


@pytest.mark.parametrize(
    "exc",
    [
        requests.exceptions.Timeout("read timed out"),
        requests.exceptions.ConnectionError("connection refused"),
    ],
)
def test_fetch_propagates_network_errors(
    monkeypatch: pytest.MonkeyPatch,
    exc: requests.exceptions.RequestException,
) -> None:
    """Мережеві помилки й таймаути передаються з requests.get."""
    fake_get = Mock(side_effect=exc)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    with pytest.raises(type(exc)):
        api_client.fetch_response("CVE-2099-10001")


@pytest.mark.parametrize("status_code", [404, 500])
def test_fetch_raises_http_error(
    monkeypatch: pytest.MonkeyPatch,
    status_code: int,
) -> None:
    """HTTP-помилка піднімається через raise_for_status із об'єктом response."""
    response = Mock(spec=requests.Response)
    response.status_code = status_code
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        f"HTTP {status_code}",
        response=response,
    )

    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    with pytest.raises(requests.exceptions.HTTPError) as exc_info:
        api_client.fetch_response("CVE-2099-10001")
    assert exc_info.value.response.status_code == status_code


def test_fetch_rejects_unexpected_status_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Неочікуваний статус (наприклад, 302 при allow_redirects=False) спричиняє помилку."""
    response = Mock(spec=requests.Response)
    response.status_code = 302

    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    with pytest.raises(api_client.UnexpectedStatusError) as exc_info:
        api_client.fetch_response("CVE-2099-10001")
    assert exc_info.value.status_code == 302


def test_fetch_raises_on_invalid_json(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Некоректний JSON у відповіді піднімає JSONDecodeError."""
    response = Mock(spec=requests.Response)
    response.status_code = 200
    response.json.side_effect = requests.exceptions.JSONDecodeError(
        "Invalid JSON", "{", 1
    )

    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    with pytest.raises(requests.exceptions.JSONDecodeError):
        api_client.fetch_response("CVE-2099-10001")
