"""Інтеграційні та CLI-тести (main.py)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client, main

SAMPLE_FILE = Path(__file__).resolve().parents[1] / "data" / "nvd_sample.json"


def test_cli_local_sample_file_succeeds_without_network(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Локальний запуск із синтетичним JSON-файлом формує звіт без мережі."""
    exit_code = main.main(["--cve", "CVE-2099-10001", "--input", str(SAMPLE_FILE)])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.err == ""
    report = json.loads(captured.out)
    assert report["cve_id"] == "CVE-2099-10001"
    assert report["variant"] == 13
    assert report["observed"] == "HIGH"
    assert report["decision"] == "other"


def test_cli_local_tmp_file_review_and_utf8(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    sample_payload: dict[str, Any],
) -> None:
    """Локальний UTF-8 файл із критерієм варіанта 13 дає review та кирилицю без екранування."""
    cve = sample_payload["vulnerabilities"][0]["cve"]
    cve["descriptions"][0]["value"] = "Опис вразливості з UTF-8 та English."
    cvss_data = cve["metrics"]["cvssMetricV31"][0]["cvssData"]
    cvss_data["baseScore"] = 6.0
    cvss_data["integrityImpact"] = "LOW"

    input_file = tmp_path / "sample_review.json"
    input_file.write_text(
        json.dumps(sample_payload, ensure_ascii=False), encoding="utf-8"
    )

    exit_code = main.main(["--cve", "CVE-2099-10001", "--input", str(input_file)])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "Опис вразливості з UTF-8" in captured.out
    report = json.loads(captured.out)
    assert report["decision"] == "review"


def test_cli_missing_input_file_returns_1(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Відсутній локальний файл завершується кодом 1 і повідомленням у stderr."""
    missing = tmp_path / "missing.json"
    exit_code = main.main(["--cve", "CVE-2099-10001", "--input", str(missing)])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out == ""
    assert captured.err.strip() != ""


def test_cli_invalid_json_file_returns_1(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Некоректний JSON у файлі завершується кодом 1 і повідомленням у stderr."""
    bad_file = tmp_path / "broken.json"
    bad_file.write_text("{not valid json", encoding="utf-8")

    exit_code = main.main(["--cve", "CVE-2099-10001", "--input", str(bad_file)])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out == ""
    assert "JSON" in captured.err


def test_cli_invalid_data_structure_returns_1(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Порушення контракту структури JSON-файлу повертає код 1."""
    bad_data = tmp_path / "bad_structure.json"
    bad_data.write_text(json.dumps({"unexpected": []}), encoding="utf-8")

    exit_code = main.main(["--cve", "CVE-2099-10001", "--input", str(bad_data)])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out == ""
    assert captured.err.strip() != ""


def test_cli_network_success_with_mocked_requests(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    sample_payload: dict[str, Any],
) -> None:
    """CLI через мережевий клієнт із підміною requests.get формує коректний звіт."""
    response = Mock(spec=requests.Response)
    response.status_code = 200
    response.json.return_value = sample_payload
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))

    exit_code = main.main(["--cve", "CVE-2099-10001"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.err == ""
    report = json.loads(captured.out)
    assert report["cve_id"] == "CVE-2099-10001"
    assert report["decision"] == "other"


def test_cli_http_error_does_not_leak_secrets_or_body(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """HTTP-помилка повертає код 1, статус у stderr і не розкриває ключ або тіло відповіді."""
    monkeypatch.setenv("NVD_API_KEY", "secret-demo-key-xyz")
    response = Mock(spec=requests.Response)
    response.status_code = 404
    response.text = "SECRET_ERROR_BODY_SHOULD_NOT_LEAK"
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        "404 Client Error",
        response=response,
    )
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))

    exit_code = main.main(["--cve", "CVE-2099-10001"])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out == ""
    assert "404" in captured.err
    assert "secret-demo-key-xyz" not in captured.err
    assert "SECRET_ERROR_BODY_SHOULD_NOT_LEAK" not in captured.err


def test_cli_timeout_error_returns_1_without_raw_exception(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Таймаут завершується кодом 1 без трасування та без сирого тексту винятку."""
    monkeypatch.setattr(
        api_client.requests,
        "get",
        Mock(side_effect=requests.exceptions.Timeout("RAW_EXCEPTION_DETAIL")),
    )

    exit_code = main.main(["--cve", "CVE-2099-10001"])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out == ""
    assert captured.err.strip() != ""
    assert "RAW_EXCEPTION_DETAIL" not in captured.err


@pytest.mark.parametrize(
    "bad_args",
    [
        [],
        ["--cve", "cve-2021-44228"],
        ["--cve", "CVE-2021-123"],
        ["--cve", "CVE-21-44228"],
    ],
)
def test_cli_invalid_arguments_exit_with_code_2(
    capsys: pytest.CaptureFixture[str],
    bad_args: list[str],
) -> None:
    """Некоректні або відсутні аргументи CLI завершуються SystemExit(2)."""
    with pytest.raises(SystemExit) as exc_info:
        main.main(bad_args)
    captured = capsys.readouterr()

    assert exc_info.value.code == 2
    assert captured.err.strip() != ""


@pytest.mark.parametrize("bad_variant", [0, 16, True])
def test_cli_invalid_variant_returns_2(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    bad_variant: Any,
) -> None:
    """Некоректний VARIANT_NUMBER у модулі main повертає код 2."""
    monkeypatch.setattr(main, "VARIANT_NUMBER", bad_variant)
    exit_code = main.main(["--cve", "CVE-2099-10001", "--input", str(SAMPLE_FILE)])
    captured = capsys.readouterr()

    assert exit_code == 2
    assert captured.out == ""
    assert captured.err.strip() != ""


def test_cli_variant_override_via_monkeypatch(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Підміна VARIANT_NUMBER у модулі main змінює правило перевірки."""
    monkeypatch.setattr(main, "VARIANT_NUMBER", 1)
    exit_code = main.main(["--cve", "CVE-2099-10001", "--input", str(SAMPLE_FILE)])
    captured = capsys.readouterr()

    assert exit_code == 0
    report = json.loads(captured.out)
    assert report["variant"] == 1
    assert report["decision"] == "review"
