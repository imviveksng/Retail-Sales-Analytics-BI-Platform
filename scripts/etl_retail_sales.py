"""Validate retail transaction lines and produce deterministic CSV and quality files."""
from __future__ import annotations

import argparse
import csv
import json
import logging
import re
from collections import Counter
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from uuid import uuid4

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data/raw/retail_sales_sample.csv"
PROCESSED = ROOT / "data/processed"
REFERENCE = PROCESSED / "demo_metrics.json"
REQUIRED_COLUMNS = [
    "transaction_id", "order_id", "order_date", "product_id", "product_name",
    "category", "subcategory", "brand", "customer_id", "customer_segment",
    "region", "city", "quantity", "unit_price", "unit_cost", "discount_pct",
]
FINANCIAL_COLUMNS = ["gross_sales", "discount_amount", "net_sales", "total_cost", "gross_profit"]
CLEAN_COLUMNS = REQUIRED_COLUMNS + FINANCIAL_COLUMNS + ["date_key"]
ID_PATTERNS = {"transaction_id": r"T[0-9]{6}", "order_id": r"O[0-9]{5}",
               "product_id": r"P[0-9]{3}", "customer_id": r"C[0-9]{4}"}
CENT = Decimal("0.01")
DISCOUNT_UPPER_LIMIT = Decimal("0.50")
log = logging.getLogger(__name__)


def load_raw_data(input_path: Path) -> pd.DataFrame:
    """Check the entire CSV shape before processing any records."""
    with input_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        missing = sorted(set(REQUIRED_COLUMNS) - set(header))
        if missing:
            raise ValueError(f"Missing required columns: {missing}")
        if len(header) != len(REQUIRED_COLUMNS):
            raise ValueError("Duplicate or unexpected column")
        rows = []
        for row in reader:
            if len(row) != len(header):
                raise ValueError(f"Wrong field count at line {reader.line_num}")
            rows.append(row)
    if not rows:
        raise ValueError("No data rows")
    log.info("Read %d records", len(rows))
    return pd.DataFrame(rows, columns=header)


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_financials(quantity: int, price: Decimal, cost: Decimal, rate: Decimal) -> dict:
    """Round the line discount once, then subtract it to keep the ledger balanced."""
    gross = money(quantity * price)
    discount = money(gross * rate)
    net = gross - discount
    total_cost = money(quantity * cost)
    return dict(gross_sales=gross, discount_amount=discount, net_sales=net,
                total_cost=total_cost, gross_profit=net - total_cost)


def validate_line(row: dict, as_of: date) -> dict:
    """Normalize a copy of the source fields and report the first failing rule."""
    for field, value in row.items():
        if pd.isna(value) or not str(value).strip():
            raise ValueError(f"missing {field}")
        if "\x00" in str(value):
            raise ValueError(f"invalid {field}")
        row[field] = " ".join(str(value).split())
    for field, pattern in ID_PATTERNS.items():
        row[field] = row[field].upper()
        if not re.fullmatch(pattern, row[field]):
            raise ValueError(f"invalid {field}")
    try:
        day = date.fromisoformat(row["order_date"])
        if day.isoformat() != row["order_date"]:
            raise ValueError
    except ValueError:
        raise ValueError("invalid order_date") from None
    if day > as_of:
        raise ValueError("future order_date")
    row["date_key"] = int(day.isoformat().replace("-", ""))
    if not re.fullmatch(r"[0-9]{1,10}", row["quantity"]) or not 1 <= int(row["quantity"]) <= 2147483647:
        raise ValueError("invalid quantity")
    row["quantity"] = int(row["quantity"])
    for field in ("unit_price", "unit_cost", "discount_pct"):
        pattern = r"[0-9](?:\.[0-9]{1,4})?" if field == "discount_pct" else r"[0-9]{1,10}(?:\.[0-9]{1,2})?"
        if not re.fullmatch(pattern, row[field]):
            raise ValueError(f"invalid {field}")
        row[field] = Decimal(row[field])
    if row["discount_pct"] > DISCOUNT_UPPER_LIMIT:
        raise ValueError("invalid discount_pct")
    row.update(calculate_financials(row["quantity"], row["unit_price"], row["unit_cost"], row["discount_pct"]))
    return row


def clean_and_transform(data: pd.DataFrame, as_of: date | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Keep the first valid line per transaction ID. Preserve rejected input verbatim."""
    accepted, rejected, seen = [], [], set()
    cutoff = as_of or date.today()
    for raw in data[REQUIRED_COLUMNS].to_dict("records"):
        try:
            row = validate_line(raw.copy(), cutoff)
            if row["transaction_id"] in seen:
                raise ValueError("duplicate transaction_id")
            seen.add(row["transaction_id"])
            accepted.append(row)
        except ValueError as exc:
            rejected.append({**raw, "rejection_reason": str(exc)})
    clean = pd.DataFrame(accepted, columns=CLEAN_COLUMNS)
    # Normalize reporting labels without changing brand names or product spelling.
    for field in ("region", "category", "customer_segment"):
        clean[field] = clean[field].map(str.title)
    return clean, pd.DataFrame(rejected, columns=REQUIRED_COLUMNS + ["rejection_reason"])


def validate_output(data: pd.DataFrame) -> dict:
    """Compute exact controls. JSON stores decimals as strings, undefined ratios as null."""
    if not data["transaction_id"].is_unique:
        raise ValueError("Duplicate transaction in output")
    totals = {field: sum(data[field], Decimal(0)) for field in FINANCIAL_COLUMNS}
    net, profit = totals["net_sales"], totals["gross_profit"]
    return {
        "records": len(data),
        "distinct_order_ids": data["order_id"].nunique(),
        "units": sum(data["quantity"]),
        **{key: str(money(value)) for key, value in totals.items()},
        "gross_margin_pct": str(money(100 * profit / net)) if net else None,
        "avg_net_per_line": str(money(net / len(data))) if len(data) else None,
        "date_start": min(data["order_date"], default=None),
        "date_end": max(data["order_date"], default=None),
    }


def profile_data(clean: pd.DataFrame, rejected: pd.DataFrame) -> dict:
    """Count IDs associated with multiple values, regardless of repeated identical rows."""
    orders = clean.groupby("order_id")[["customer_id", "order_date"]].nunique()
    customers = clean.groupby("customer_id")[["city", "region", "customer_segment"]].nunique()
    return {
        "input_rows": len(clean) + len(rejected),
        "accepted": len(clean),
        "rejected": len(rejected),
        "reasons": dict(Counter(rejected["rejection_reason"])),
        "products": clean["product_id"].nunique(),
        "customers": len(customers),
        "order_ids_with_multiple_customers": int((orders.customer_id > 1).sum()),
        "order_ids_with_multiple_dates": int((orders.order_date > 1).sum()),
        "customers_with_multiple_values": (customers > 1).sum().to_dict(),
        "customers_with_any_change": int((customers > 1).any(axis=1).sum()),
    }


def run_pipeline(source: Path, destination: Path, reference: Path | None = None) -> dict:
    """Validate before publishing. A failed comparison leaves existing outputs untouched."""
    names = ["retail_sales_clean.csv", "retail_sales_rejected.csv", "quality_report.json"]
    targets = [(destination / name).resolve() for name in names]
    if source.resolve() in targets or (reference and reference.resolve() in targets):
        raise ValueError("An output would replace an input")
    if destination.resolve() == PROCESSED.resolve() and (
        source.resolve() != INPUT.resolve() or not reference or reference.resolve() != REFERENCE.resolve()
    ):
        raise ValueError("Use a separate output directory for custom data")
    raw = load_raw_data(source)
    clean, rejected = clean_and_transform(raw)
    metrics = validate_output(clean)
    if reference is not None and (len(rejected) or metrics != json.loads(reference.read_text(encoding="utf8"))):
        raise ValueError("Reference mismatch or unexpected rejections")
    quality = profile_data(clean, rejected)
    quality["metrics"] = metrics
    destination.mkdir(parents=True, exist_ok=True)
    stage = destination / f".{uuid4().hex}.tmp"
    stage.mkdir()
    try:
        for frame, name in zip((clean, rejected), names[:2]):
            frame.to_csv(stage / name, index=False, lineterminator="\n")
        (stage / names[2]).write_text(json.dumps(quality, indent=2) + "\n", encoding="utf8", newline="\n")
        for name in names:
            (stage / name).replace(destination / name)
    finally:
        for name in names:
            (stage / name).unlink(missing_ok=True)
        stage.rmdir()
    log.info("Accepted %d, rejected %d, net sales INR %s", len(clean), len(rejected), metrics["net_sales"])
    return quality


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    if bool(args.input) != bool(args.output_dir):
        parser.error("Custom input and output directory must be provided together")
    try:
        run_pipeline(args.input or INPUT, args.output_dir or PROCESSED, None if args.input else REFERENCE)
    except (ValueError, OSError, csv.Error) as exc:
        parser.exit(1, f"ETL failed: {exc}\n")


if __name__ == "__main__":
    main()
