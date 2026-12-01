"""Перевірка структури відповіді NVD та аналіз за правилом варіанта."""

from __future__ import annotations

import math
from typing import Any

VARIANT_RULES: dict[int, dict[str, Any]] = {
    1: {"threshold": 7.0, "field": "attackVector", "expected": "NETWORK"},
    2: {"threshold": 8.0, "field": "attackComplexity", "expected": "LOW"},
    3: {"threshold": 7.0, "field": "privilegesRequired", "expected": "NONE"},
    4: {"threshold": 8.0, "field": "userInteraction", "expected": "NONE"},
    5: {"threshold": 7.0, "field": "confidentialityImpact", "expected": "HIGH"},
    6: {"threshold": 7.0, "field": "integrityImpact", "expected": "HIGH"},
    7: {"threshold": 7.0, "field": "availabilityImpact", "expected": "HIGH"},
    8: {"threshold": 9.0, "field": "scope", "expected": "CHANGED"},
    9: {"threshold": 5.0, "field": "attackVector", "expected": "LOCAL"},
    10: {"threshold": 6.0, "field": "privilegesRequired", "expected": "LOW"},
    11: {"threshold": 6.0, "field": "userInteraction", "expected": "REQUIRED"},
    12: {"threshold": 6.0, "field": "confidentialityImpact", "expected": "LOW"},
    13: {"threshold": 6.0, "field": "integrityImpact", "expected": "LOW"},
    14: {"threshold": 6.0, "field": "availabilityImpact", "expected": "LOW"},
    15: {"threshold": 8.0, "field": "attackComplexity", "expected": "HIGH"},
}

ALLOWED_CVSS_FIELD_VALUES: dict[str, frozenset[str]] = {
    "attackVector": frozenset({"NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"}),
    "attackComplexity": frozenset({"LOW", "HIGH"}),
    "privilegesRequired": frozenset({"NONE", "LOW", "HIGH"}),
    "userInteraction": frozenset({"NONE", "REQUIRED"}),
    "scope": frozenset({"UNCHANGED", "CHANGED"}),
    "confidentialityImpact": frozenset({"NONE", "LOW", "HIGH"}),
    "integrityImpact": frozenset({"NONE", "LOW", "HIGH"}),
    "availabilityImpact": frozenset({"NONE", "LOW", "HIGH"}),
}


def _ensure(condition: bool, message: str) -> None:
    """Підняти ValueError, якщо порушено контракт структури або значень даних."""
    if not condition:
        raise ValueError(message)


def validate_variant(variant: Any) -> int:
    """Перевірити, що номер варіанта є цілим числом від 1 до 15 (не bool)."""
    _ensure(
        not isinstance(variant, bool)
        and isinstance(variant, int)
        and 1 <= variant <= 15,
        "Номер варіанта має бути цілим числом від 1 до 15.",
    )
    return variant


def _extract_nonempty_str(container: dict[str, Any], key: str) -> str | None:
    """Повернути непорожній рядок за ключем або None, якщо ключ відсутній."""
    if key not in container:
        return None
    value = container[key]
    _ensure(
        isinstance(value, str) and bool(value.strip()),
        f"Поле '{key}' має бути непорожнім рядком.",
    )
    return value


def _extract_english_description(cve: dict[str, Any]) -> str | None:
    """Перевірити descriptions і повернути перший непорожній англійський опис."""
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    _ensure(isinstance(descriptions, list), "Поле 'descriptions' має бути списком.")

    first_english: str | None = None
    for item in descriptions:
        _ensure(isinstance(item, dict), "Елемент 'descriptions' має бути словником.")
        lang = item.get("lang")
        value = item.get("value")
        _ensure(
            isinstance(lang, str) and isinstance(value, str),
            "Кожен опис у 'descriptions' має містити рядки 'lang' і 'value'.",
        )
        if first_english is None and lang == "en" and value.strip():
            first_english = value
    return first_english


def _select_v31_metric(cve: dict[str, Any]) -> dict[str, Any] | None:
    """Вибрати першу оцінку CVSS v3.1 (пріоритет type='Primary') або None."""
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    _ensure(isinstance(metrics, dict), "Поле 'metrics' має бути словником.")

    if "cvssMetricV31" not in metrics:
        return None
    v31_list = metrics["cvssMetricV31"]
    _ensure(isinstance(v31_list, list), "Поле 'cvssMetricV31' має бути списком.")
    if not v31_list:
        return None

    for item in v31_list:
        _ensure(
            isinstance(item, dict), "Елементи 'cvssMetricV31' мають бути словниками."
        )

    for item in v31_list:
        if item.get("type") == "Primary":
            return item
    return v31_list[0]


def _validate_base_score(cvss_data: dict[str, Any]) -> int | float:
    """Перевірити, що baseScore є скінченним числом від 0 до 10 (не bool)."""
    _ensure("baseScore" in cvss_data, "У вибраній оцінці відсутнє поле 'baseScore'.")
    score = cvss_data["baseScore"]
    _ensure(
        not isinstance(score, bool)
        and isinstance(score, (int, float))
        and math.isfinite(score)
        and 0 <= score <= 10,
        "Поле 'baseScore' має бути скінченним числом від 0 до 10.",
    )
    return score


def extract_record(payload: Any, cve_id: str) -> dict[str, Any] | None:
    """Перевірити відповідь NVD і повернути внутрішній запис або None.

    Формат внутрішнього запису (словник):
        - ``cve_id`` (str): запитаний ідентифікатор CVE;
        - ``vuln_status`` (str | None): статус уразливості NVD або None;
        - ``description`` (str | None): перший непорожній англійський опис або None;
        - ``cvss_version`` (str | None): версія ``"3.1"`` або None;
        - ``score`` (int | float | None): базова оцінка CVSS v3.1 або None;
        - ``score_source`` (str | None): джерело вибраної оцінки або None;
        - ``vector`` (str | None): рядок вектора CVSS v3.1 або None;
        - ``cvss_data`` (dict[str, Any] | None): копія словника ``cvssData`` вибраної
          оцінки для подальшої перевірки поля варіанта у ``build_report``, або None.
    """
    _ensure(
        isinstance(cve_id, str) and bool(cve_id),
        "Ідентифікатор CVE має бути непорожнім рядком.",
    )
    _ensure(
        isinstance(payload, dict), "Кореневий об'єкт відповіді NVD має бути словником."
    )
    _ensure(
        "vulnerabilities" in payload and isinstance(payload["vulnerabilities"], list),
        "Відповідь NVD має містити список 'vulnerabilities'.",
    )

    vulnerabilities = payload["vulnerabilities"]
    _ensure(
        len(vulnerabilities) <= 1,
        "Очікується нуль або один елемент у 'vulnerabilities'.",
    )
    if not vulnerabilities:
        return None

    entry = vulnerabilities[0]
    _ensure(
        isinstance(entry, dict) and isinstance(entry.get("cve"), dict),
        "Елемент 'vulnerabilities' має містити словник 'cve'.",
    )

    cve = entry["cve"]
    found_id = cve.get("id")
    _ensure(
        isinstance(found_id, str) and found_id == cve_id,
        "Поле 'cve.id' у відповіді не збігається із запитаним CVE.",
    )

    vuln_status = _extract_nonempty_str(cve, "vulnStatus")
    description = _extract_english_description(cve)

    base_record: dict[str, Any] = {
        "cve_id": cve_id,
        "vuln_status": vuln_status,
        "description": description,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "cvss_data": None,
    }

    if vuln_status is None or vuln_status == "Rejected":
        return base_record

    selected_metric = _select_v31_metric(cve)
    if selected_metric is None:
        return base_record

    cvss_data = selected_metric.get("cvssData")
    _ensure(
        isinstance(cvss_data, dict),
        "Вибраний елемент CVSS v3.1 має містити словник 'cvssData'.",
    )

    score = _validate_base_score(cvss_data)
    cvss_version = _extract_nonempty_str(cvss_data, "version")
    _ensure(
        cvss_version is None or cvss_version == "3.1",
        "Поле 'cvssData.version' має дорівнювати '3.1'.",
    )

    vector = _extract_nonempty_str(cvss_data, "vectorString")
    score_source = _extract_nonempty_str(selected_metric, "source")

    base_record.update(
        {
            "cvss_version": cvss_version,
            "score": score,
            "score_source": score_source,
            "vector": vector,
            "cvss_data": dict(cvss_data),
        }
    )
    return base_record


def build_report(
    record: dict[str, Any] | None,
    cve_id: str,
    variant: int,
) -> dict[str, Any]:
    """Застосувати правило варіанта до внутрішнього запису та сформувати звіт."""
    validated_variant = validate_variant(variant)
    _ensure(
        isinstance(cve_id, str) and bool(cve_id),
        "Ідентифікатор CVE має бути непорожнім рядком.",
    )

    rule = dict(VARIANT_RULES[validated_variant])
    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": validated_variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": rule,
        "observed": None,
        "decision": "not_found",
    }

    if record is None:
        return report

    _ensure(isinstance(record, dict), "Внутрішній запис має бути словником або None.")
    _ensure(
        record.get("cve_id") in (None, cve_id),
        "Ідентифікатор CVE у записі не збігається із запитаним.",
    )

    vuln_status = record.get("vuln_status")
    description = record.get("description")
    report["description"] = description
    report["vuln_status"] = vuln_status

    if vuln_status == "Rejected":
        report["decision"] = "rejected"
        return report

    score = record.get("score")
    cvss_data = record.get("cvss_data")
    if vuln_status is None or score is None or not isinstance(cvss_data, dict):
        report["decision"] = "insufficient_data"
        return report

    report["cvss_version"] = record.get("cvss_version")
    report["score"] = score
    report["score_source"] = record.get("score_source")
    report["vector"] = record.get("vector")

    field_name = rule["field"]
    if field_name not in cvss_data:
        report["decision"] = "insufficient_data"
        return report

    observed = cvss_data[field_name]
    allowed_values = ALLOWED_CVSS_FIELD_VALUES[field_name]
    _ensure(
        isinstance(observed, str) and observed in allowed_values,
        f"Недопустиме значення поля '{field_name}' у cvssData.",
    )

    report["observed"] = observed
    if score >= rule["threshold"] and observed == rule["expected"]:
        report["decision"] = "review"
    else:
        report["decision"] = "other"
    return report
