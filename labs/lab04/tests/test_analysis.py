"""Тести перевірки структури даних і правила варіанта 13 (analysis.py)."""

from __future__ import annotations

import copy
import math
from typing import Any

import pytest

from labs.lab04 import analysis

CVE_ID = "CVE-2099-10001"
VARIANT = 13


@pytest.mark.parametrize(
    ("score", "integrity_impact", "expected_decision"),
    [
        (5.9, "LOW", "other"),
        (6.0, "LOW", "review"),
        (6.1, "LOW", "review"),
        (9.8, "LOW", "review"),
        (9.8, "HIGH", "other"),
        (8.5, "NONE", "other"),
    ],
)
def test_variant_13_threshold_and_field_decisions(
    sample_payload: dict[str, Any],
    score: float,
    integrity_impact: str,
    expected_decision: str,
) -> None:
    """Перевірити межу порога 6.0 (нижче, на порозі, вище) та ознаку integrityImpact."""
    cvss_data = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][
        0
    ]["cvssData"]
    cvss_data["baseScore"] = score
    cvss_data["integrityImpact"] = integrity_impact

    record = analysis.extract_record(sample_payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["decision"] == expected_decision
    assert report["observed"] == integrity_impact
    assert report["score"] == score
    assert report["rule"] == {
        "threshold": 6.0,
        "field": "integrityImpact",
        "expected": "LOW",
    }


def test_sample_payload_produces_other_for_variant_13(
    sample_payload: dict[str, Any],
) -> None:
    """Синтетична відповідь із integrityImpact=HIGH дає other для варіанта 13."""
    before = copy.deepcopy(sample_payload)
    record = analysis.extract_record(sample_payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert sample_payload == before
    assert report == {
        "cve_id": "CVE-2099-10001",
        "variant": 13,
        "description": "Synthetic vulnerability for offline API testing.",
        "vuln_status": "Analyzed",
        "cvss_version": "3.1",
        "score": 9.8,
        "score_source": "nvd@nist.gov",
        "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        "rule": {
            "threshold": 6.0,
            "field": "integrityImpact",
            "expected": "LOW",
        },
        "observed": "HIGH",
        "decision": "other",
    }


def test_record_not_found() -> None:
    """Порожній список vulnerabilities формує стан not_found із null-полями."""
    payload = {"vulnerabilities": []}
    record = analysis.extract_record(payload, CVE_ID)
    assert record is None

    report = analysis.build_report(record, CVE_ID, VARIANT)
    assert report == {
        "cve_id": CVE_ID,
        "variant": 13,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": {
            "threshold": 6.0,
            "field": "integrityImpact",
            "expected": "LOW",
        },
        "observed": None,
        "decision": "not_found",
    }


def test_rejected_status_ignores_high_score(sample_payload: dict[str, Any]) -> None:
    """Статус Rejected формує rejected і не переносить оцінку у звіт."""
    cve = sample_payload["vulnerabilities"][0]["cve"]
    cve["vulnStatus"] = "Rejected"
    cve["metrics"]["cvssMetricV31"][0]["cvssData"]["baseScore"] = "broken"

    record = analysis.extract_record(sample_payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["description"] == "Synthetic vulnerability for offline API testing."
    assert report["score"] is None
    assert report["observed"] is None
    assert report["cvss_version"] is None


def test_missing_vuln_status_yields_insufficient_data(
    sample_payload: dict[str, Any],
) -> None:
    """Відсутній vulnStatus формує insufficient_data без аналізу оцінок."""
    cve = sample_payload["vulnerabilities"][0]["cve"]
    del cve["vulnStatus"]

    record = analysis.extract_record(sample_payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] is None
    assert report["score"] is None
    assert report["observed"] is None


@pytest.mark.parametrize("remove_target", ["metrics", "cvssMetricV31", "empty_list"])
def test_missing_v31_metrics_yields_insufficient_data(
    sample_payload: dict[str, Any],
    remove_target: str,
) -> None:
    """Відсутність metrics, cvssMetricV31 або порожній список дають insufficient_data."""
    cve = sample_payload["vulnerabilities"][0]["cve"]
    if remove_target == "metrics":
        del cve["metrics"]
    elif remove_target == "cvssMetricV31":
        del cve["metrics"]["cvssMetricV31"]
    else:
        cve["metrics"]["cvssMetricV31"] = []

    record = analysis.extract_record(sample_payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] == "Analyzed"
    assert report["score"] is None
    assert report["observed"] is None


def test_missing_variant_field_yields_insufficient_data(
    sample_payload: dict[str, Any],
) -> None:
    """Відсутність поля integrityImpact у cvssData означає брак даних."""
    cvss_data = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][
        0
    ]["cvssData"]
    del cvss_data["integrityImpact"]

    record = analysis.extract_record(sample_payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["decision"] == "insufficient_data"
    assert report["score"] == 9.8
    assert report["observed"] is None


def test_primary_metric_priority_over_preceding_secondary(
    sample_payload: dict[str, Any],
) -> None:
    """Перша оцінка Primary має пріоритет над попередньою Secondary."""
    primary = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]
    secondary = copy.deepcopy(primary)
    secondary["type"] = "Secondary"
    secondary["source"] = "secondary@example.org"
    secondary["cvssData"]["baseScore"] = 4.0
    secondary["cvssData"]["integrityImpact"] = "LOW"

    primary["cvssData"]["baseScore"] = 7.5
    primary["cvssData"]["integrityImpact"] = "LOW"

    second_primary = copy.deepcopy(primary)
    second_primary["source"] = "other-primary@example.org"
    second_primary["cvssData"]["baseScore"] = 2.0

    sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"] = [
        secondary,
        primary,
        second_primary,
    ]

    record = analysis.extract_record(sample_payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["score"] == 7.5
    assert report["score_source"] == "nvd@nist.gov"
    assert report["decision"] == "review"


def test_first_metric_selected_when_no_primary(
    sample_payload: dict[str, Any],
) -> None:
    """За відсутності Primary вибирається перша оцінка у списку."""
    first = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0]
    first["type"] = "Secondary"
    first["source"] = "first-secondary@example.org"
    first["cvssData"]["baseScore"] = 6.0
    first["cvssData"]["integrityImpact"] = "LOW"

    second = copy.deepcopy(first)
    second["source"] = "second-secondary@example.org"
    second["cvssData"]["baseScore"] = 9.0
    second["cvssData"]["integrityImpact"] = "HIGH"

    sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"] = [
        first,
        second,
    ]

    record = analysis.extract_record(sample_payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["score"] == 6.0
    assert report["score_source"] == "first-secondary@example.org"
    assert report["decision"] == "review"


def test_optional_description_and_cvss_metadata_handling(
    sample_payload: dict[str, Any],
) -> None:
    """Коректно обирає перший непорожній англійський опис і пропускає відсутні опційні поля."""
    cve = sample_payload["vulnerabilities"][0]["cve"]
    cve["descriptions"] = [
        {"lang": "es", "value": "Descripción en español"},
        {"lang": "en", "value": "   "},
        {"lang": "en", "value": "First valid English description."},
    ]
    metric = cve["metrics"]["cvssMetricV31"][0]
    del metric["source"]
    del metric["cvssData"]["version"]
    del metric["cvssData"]["vectorString"]

    record = analysis.extract_record(sample_payload, CVE_ID)
    report = analysis.build_report(record, CVE_ID, VARIANT)

    assert report["description"] == "First valid English description."
    assert report["score_source"] is None
    assert report["cvss_version"] is None
    assert report["vector"] is None


@pytest.mark.parametrize("bad_value", [None, "", "MEDIUM", 123, True])
def test_invalid_variant_field_value_raises_value_error(
    sample_payload: dict[str, Any],
    bad_value: Any,
) -> None:
    """Некоректний тип або значення integrityImpact спричиняє ValueError."""
    cvss_data = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][
        0
    ]["cvssData"]
    cvss_data["integrityImpact"] = bad_value

    record = analysis.extract_record(sample_payload, CVE_ID)
    with pytest.raises(ValueError):
        analysis.build_report(record, CVE_ID, VARIANT)


@pytest.mark.parametrize(
    "bad_score",
    [True, False, "9.8", -0.1, 10.1, math.nan, math.inf, -math.inf, None],
)
def test_invalid_base_score_raises_value_error(
    sample_payload: dict[str, Any],
    bad_score: Any,
) -> None:
    """Некоректний baseScore (bool, рядок, поза 0..10, NaN, inf) піднімає ValueError."""
    cvss_data = sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][
        0
    ]["cvssData"]
    cvss_data["baseScore"] = bad_score

    with pytest.raises(ValueError):
        analysis.extract_record(sample_payload, CVE_ID)


def test_invalid_contracts_raise_value_error(sample_payload: dict[str, Any]) -> None:
    """Порушення структури відповіді NVD спричиняє ValueError."""
    bad_id_payload = copy.deepcopy(sample_payload)
    bad_id_payload["vulnerabilities"][0]["cve"]["id"] = "CVE-2021-44228"
    with pytest.raises(ValueError):
        analysis.extract_record(bad_id_payload, CVE_ID)

    bad_metrics_payload = copy.deepcopy(sample_payload)
    bad_metrics_payload["vulnerabilities"][0]["cve"]["metrics"] = None
    with pytest.raises(ValueError):
        analysis.extract_record(bad_metrics_payload, CVE_ID)

    bad_version_payload = copy.deepcopy(sample_payload)
    bad_version_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0][
        "cvssData"
    ]["version"] = "3.0"
    with pytest.raises(ValueError):
        analysis.extract_record(bad_version_payload, CVE_ID)

    multi_payload = copy.deepcopy(sample_payload)
    multi_payload["vulnerabilities"].append(
        copy.deepcopy(sample_payload["vulnerabilities"][0])
    )
    with pytest.raises(ValueError):
        analysis.extract_record(multi_payload, CVE_ID)


@pytest.mark.parametrize("bad_variant", [0, 16, True, "13", None])
def test_invalid_variant_number_raises_value_error(bad_variant: Any) -> None:
    """Некоректний номер варіанта піднімає ValueError."""
    with pytest.raises(ValueError):
        analysis.build_report(None, CVE_ID, bad_variant)
