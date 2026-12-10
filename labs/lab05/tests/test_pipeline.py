"""Автоматизовані перевірки парсингу, очищення, аналізу та CLI для лаб. роботи №5."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from labs.lab05.analysis import (
    analyze_records,
    clean_records,
    compute_pearson_correlation,
)
from labs.lab05.main import main
from labs.lab05.parsing import RAW_COLUMNS, PageStructureError, parse_page


def test_parse_page_extracts_only_cards_inside_measurements() -> None:
    """Картка в контейнері потрапляє до таблиці, елемент поза контейнером пропускається."""
    html = """
    <html>
      <body>
        <aside><article class="measurement" data-id="OUTSIDE"><span class="x">1</span></article></aside>
        <main id="measurements">
          <article class="measurement featured" data-id=" V13-001 ">
            <h2>Спостереження <span>1</span></h2>
            <time datetime="2026-10-19">Дата: 2026-10-19</time>
            <span class="group"> group-1 </span>
            <span class="x"> 15 </span>
            <span class="y"> 250,50 </span>
          </article>
        </main>
      </body>
    </html>
    """
    records = parse_page(html, "page_1.html")
    assert len(records) == 1
    assert records[0] == {
        "source_file": "page_1.html",
        "card_index": 1,
        "record_id": "V13-001",
        "observed_at": "2026-10-19",
        "group": "group-1",
        "x": "15",
        "y": "250,50",
    }


def test_parse_page_raises_on_missing_container_or_cards() -> None:
    """Відсутній контейнер або картки викликають PageStructureError."""
    with pytest.raises(PageStructureError):
        parse_page("<html><body><p>No main</p></body></html>", "page_1.html")

    with pytest.raises(PageStructureError):
        parse_page(
            '<html><body><main id="measurements"></main></body></html>', "page_1.html"
        )


def test_cleaning_comma_missing_y_and_rejected_rows() -> None:
    """Число з комою перетворюється, пропуск y зберігається, а помилковий текст відхиляється."""
    raw = pd.DataFrame(
        [
            {
                "source_file": "page_1.html",
                "card_index": 1,
                "record_id": "V13-001",
                "observed_at": "2026-10-19",
                "group": "group-1",
                "x": "10,5",
                "y": "350,25",
            },
            {
                "source_file": "page_1.html",
                "card_index": 2,
                "record_id": "V13-002",
                "observed_at": "2026-10-19",
                "group": "group-2",
                "x": "20",
                "y": "—",
            },
            {
                "source_file": "page_1.html",
                "card_index": 3,
                "record_id": "V13-003",
                "observed_at": "2026-10-19",
                "group": "group-3",
                "x": "30",
                "y": "помилка",
            },
            {
                "source_file": "page_1.html",
                "card_index": 4,
                "record_id": "V13-004",
                "observed_at": "2026-02-30",
                "group": "group-4",
                "x": "40",
                "y": "100",
            },
        ],
        columns=RAW_COLUMNS,
    )

    clean_df, rejected_df, quality = clean_records(raw)
    assert quality == {
        "raw_count": 4,
        "rejected_count": 2,
        "duplicate_count": 0,
        "clean_count": 2,
        "missing_y_count": 1,
    }
    assert clean_df.loc[0, "x"] == pytest.approx(10.5)
    assert clean_df.loc[0, "y"] == pytest.approx(350.25)
    assert pd.isna(clean_df.loc[1, "y"])
    assert list(rejected_df["record_id"]) == ["V13-003", "V13-004"]
    assert all(bool(str(r).strip()) for r in rejected_df["reason"])


def test_duplicate_record_id_keeps_first_occurrence() -> None:
    """При повторенні record_id зберігається перший придатний запис."""
    raw = pd.DataFrame(
        [
            {
                "source_file": "page_1.html",
                "card_index": 1,
                "record_id": "V13-001",
                "observed_at": "2026-10-19",
                "group": "group-1",
                "x": "10",
                "y": "100",
            },
            {
                "source_file": "page_2.html",
                "card_index": 5,
                "record_id": "V13-001",
                "observed_at": "2026-10-20",
                "group": "group-1",
                "x": "99",
                "y": "999",
            },
        ],
        columns=RAW_COLUMNS,
    )

    clean_df, rejected_df, quality = clean_records(raw)
    assert rejected_df.empty
    assert quality["duplicate_count"] == 1
    assert quality["clean_count"] == 1
    assert clean_df.loc[0, "source_file"] == "page_1.html"
    assert clean_df.loc[0, "card_index"] == 1
    assert clean_df.loc[0, "x"] == pytest.approx(10.0)


def test_control_example_from_manual_section_6_2() -> None:
    """Контрольний приклад із розділу 6.2: x=[1,2,3], y=[10,None,30], T=30."""
    raw = pd.DataFrame(
        [
            {
                "source_file": "page_1.html",
                "card_index": 1,
                "record_id": "C-001",
                "observed_at": "2026-10-19",
                "group": "group-1",
                "x": "1",
                "y": "10",
            },
            {
                "source_file": "page_1.html",
                "card_index": 2,
                "record_id": "C-002",
                "observed_at": "2026-10-19",
                "group": "group-1",
                "x": "2",
                "y": "",
            },
            {
                "source_file": "page_1.html",
                "card_index": 3,
                "record_id": "C-003",
                "observed_at": "2026-10-19",
                "group": "group-1",
                "x": "3",
                "y": "30",
            },
        ],
        columns=RAW_COLUMNS,
    )

    result = analyze_records(raw, variant=13, threshold=30)
    summary = result.summary

    assert summary["quality"] == {
        "raw_count": 3,
        "rejected_count": 0,
        "duplicate_count": 0,
        "clean_count": 3,
        "missing_y_count": 1,
    }
    assert summary["numpy_summary"]["mean_y"] == pytest.approx(20.0)
    assert summary["numpy_summary"]["std_y"] == pytest.approx(10.0)
    assert summary["correlation"]["overall"] == {
        "pairs": 2,
        "r": None,
        "status": "insufficient_data",
    }
    assert summary["correlation"]["by_group"]["group-1"] == {
        "pairs": 2,
        "r": None,
        "status": "insufficient_data",
    }

    gs = result.group_summary_df.iloc[0]
    assert gs["group"] == "group-1"
    assert gs["rows"] == 3
    assert gs["known_y"] == 2
    assert gs["missing_y"] == 1
    assert gs["mean_y"] == pytest.approx(20.0)
    assert gs["median_y"] == pytest.approx(20.0)
    assert gs["above_count"] == 1


def test_negative_perfect_correlation_and_constant_input() -> None:
    """Для x=[1,2,3], y=[3,2,1] r ≈ -1, а для сталого стовпця status == constant_input."""
    df_neg = pd.DataFrame({"x": [1.0, 2.0, 3.0], "y": [3.0, 2.0, 1.0]})
    res_neg = compute_pearson_correlation(df_neg)
    assert res_neg["status"] == "ok"
    assert res_neg["pairs"] == 3
    assert res_neg["r"] == pytest.approx(-1.0)

    df_const = pd.DataFrame({"x": [100.0, 100.0, 100.0], "y": [10.0, 20.0, 30.0]})
    res_const = compute_pearson_correlation(df_const)
    assert res_const == {"pairs": 3, "r": None, "status": "constant_input"}


def test_cli_creates_outputs_and_refuses_non_empty_output_dir(tmp_path: Path) -> None:
    """CLI створює 4 файли у порожньому каталозі та відмовляється перезаписувати непорожній."""
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    html_template = """<!doctype html><html><body><main id="measurements">
    <article class="measurement" data-id="{rid}">
      <time datetime="2026-10-19">2026-10-19</time>
      <span class="group">group-1</span><span class="x">{x}</span><span class="y">{y}</span>
    </article></main></body></html>"""

    (input_dir / "page_1.html").write_text(
        html_template.format(rid="R-1", x="10", y="400"), encoding="utf-8"
    )
    (input_dir / "page_2.html").write_text(
        html_template.format(rid="R-2", x="20", y="500"), encoding="utf-8"
    )

    out_dir = tmp_path / "out"
    code = main(["--input-dir", str(input_dir), "--output-dir", str(out_dir)])
    assert code == 0
    for name in ("clean.csv", "rejected.csv", "group_summary.csv", "summary.json"):
        assert (out_dir / name).is_file()

    data = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert data["variant"] == 13
    assert data["threshold"] == 400

    # Повторний запуск у той самий непорожній каталог має завершитися помилкою (код != 0)
    code_repeat = main(["--input-dir", str(input_dir), "--output-dir", str(out_dir)])
    assert code_repeat != 0
