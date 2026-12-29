"""Kiểm tra file dữ liệu test khớp với kỳ vọng của kịch bản demo."""

import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from retail_devops.quality import PipelineMetrics, evaluate
from retail_devops.rules import normalize_status

DATA = Path(__file__).resolve().parents[1] / "data"


def _rows(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _is_valid(r):
    required = r["order_id"] and r["customer_id"] and r["order_purchase_timestamp"]
    return bool(required) and float(r["amount"]) >= 0


def test_good_file_all_valid():
    rows = _rows("orders_sample.csv")
    assert len(rows) == 10 and all(_is_valid(r) for r in rows)


def test_bad_file_has_4_invalid():
    rows = _rows("orders_bad.csv")
    assert len(rows) == 10 and sum(not _is_valid(r) for r in rows) == 4


def test_staging_quality_gate_with_sample_then_bad_file():
    def summarize(rows):
        silver = [row for row in rows if _is_valid(row)]
        revenue = defaultdict(Decimal)
        for row in {r["order_id"]: r for r in silver}.values():
            if normalize_status(row["order_status"]) == "delivered":
                day = row["order_purchase_timestamp"][:10]
                revenue[day] += Decimal(row["amount"])
        return PipelineMetrics(
            len(rows), len(silver), len(revenue), sum(v < 0 for v in revenue.values())
        ), revenue

    good = _rows("orders_sample.csv")
    metrics, sales = summarize(good)
    assert metrics == PipelineMetrics(10, 10, 4, 0)
    assert evaluate(metrics) == []
    assert sum(sales.values()) == Decimal("653.65")

    metrics, _ = summarize(good + _rows("orders_bad.csv"))
    assert metrics == PipelineMetrics(20, 16, 6, 0)
    assert evaluate(metrics) == ["Drop rate 20.00% exceeds threshold 5.00%"]
