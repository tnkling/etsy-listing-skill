"""Prepare Etsy Marketplace Insights or eRank keyword reports for seo.py, locally."""
import argparse
import csv
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
import sys
import unicodedata


PERIOD = {"etsy": "last 30 days", "erank": "monthly average over 12 months"}
FIELDS = {
    "query": ("query", "keyword", "search term", "search query"),
    "searches": ("searches", "number of searches", "etsy searches"),
    "listings": ("listings", "number of listings", "search results", "etsy listings"),
    "clicks": ("clicks", "avg clicks", "average clicks", "avg monthly clicks"),
    "ctr": ("ctr", "avg ctr", "average ctr", "avg ctr %"),
    "status": ("status",),
}
ERANK = {
    **FIELDS,
    "query": (*FIELDS["query"], "term"),
    "searches": ("searches", "avg searches", "average searches", "avg monthly searches",
                 "average monthly searches", "etsy avg searches"),
    "listings": ("listings", "etsy competition", "competition"),
}


def key(value):
    return " ".join(unicodedata.normalize("NFC", value).lower().split())


MISSING = {"", "unknown", "n/a", "na", "-", "—", "–", "no data", "plan_limited", "usage_limited"}


def number(value, percent=False):
    """Read unambiguous English displays. Preserve the original display in the report."""
    if value is None:
        return None
    text = str(value).lower().strip()
    if text in MISSING:
        return None
    if percent:
        text = text[:-1].strip() if text.endswith("%") else text
    match = re.fullmatch(r"([<>≤≥]?)\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*([km]?)", text)
    if not match:
        raise ValueError(f"Ambiguous metric {value!r}. Use plain nonnegative numbers or null")
    bound, whole, fraction, suffix = match.groups()
    if fraction and not (suffix or percent):
        raise ValueError(f"Check count format {value!r}. Use whole numbers")
    if bound:
        return None
    return Decimal(whole.replace(",", "") + (fraction or "")) * {"":1, "k":1000, "m":1000000}[suffix]


def display(metric, field):
    """Read eRank connector display cells, never internal sort values or trend data."""
    if not isinstance(metric, dict):
        return metric
    if "value" not in metric or metric.get("suffix") not in (None, "", "%", "K", "M", "k", "m"):
        raise ValueError(f"Check eRank {field} cell and map its visible value manually")
    value = metric["value"]
    suffix = metric.get("suffix")
    if value is None or not suffix:
        return value
    if str(value).lower().strip() in MISSING:
        return value
    return str(value) if str(value).endswith(suffix) else str(value) + suffix


def normalize(row, source, market):
    if not isinstance(row, dict) or None in row:
        raise ValueError("Expected an object or correctly quoted CSV row")
    fields = ERANK if source == "erank" else FIELDS
    lookup = {alias: name for name, aliases in fields.items() for alias in aliases
              if source == "erank" or name not in ("clicks", "ctr")}
    cleaned = {}
    for header, value in row.items():
        column = key(header.replace(".", "").replace("_", " "))
        if column == "marketplace" and key(str(value)) != "etsy":
            raise ValueError("Expected Etsy marketplace data")
        if column in ("country", "market") and key(str(value)) != key(market):
            raise ValueError("Check the row against the requested market")
        field = lookup.get(column)
        if field:
            if field in cleaned:
                raise ValueError(f"Ambiguous {field} columns")
            if source == "erank" and field in ("searches", "clicks", "ctr", "listings"):
                value = display(value, field)
            cleaned[field] = value.strip() if isinstance(value, str) else value
    if not isinstance(cleaned.get("query"), str) or not cleaned["query"] or "searches" not in cleaned:
        raise ValueError("Expected query and searches. Check the provider, headers and delimiter")
    for field in ("searches", "listings", "clicks", "ctr"):
        number(cleaned.get(field), field == "ctr")
    status = cleaned.get("status") or "ok"
    if status not in ("ok", "no_data", "plan_limited", "usage_limited"):
        raise ValueError("Unrecognized search status")
    if status != "ok" and cleaned["searches"] not in (None, ""):
        raise ValueError("Unavailable searches must have a null value")
    return cleaned


def prepare(source, market, as_of, rows):
    if not isinstance(source, str) or source not in PERIOD or not isinstance(market, str) or not market.strip():
        raise ValueError("Specify source etsy or erank and a market (or unspecified)")
    if not isinstance(as_of, str) or date.fromisoformat(as_of).isoformat() != as_of:
        raise ValueError("Expected the report date as YYYY-MM-DD")
    if source == "erank" and isinstance(rows, dict):
        if str(rows.get("marketplace", "etsy")).lower() != "etsy":
            raise ValueError("Expected Etsy marketplace data")
        if "country" in rows and key(str(rows["country"])) != key(market):
            raise ValueError("Check the eRank country against the requested market")
        if rows.get("status") in ("no_data", "plan_limited", "usage_limited"):
            raise ValueError("eRank search unavailable: " + rows["status"])
        rows = rows.get("keywords", [rows])
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty list of keyword rows")
    clean, seen = [], set()
    for n, row in enumerate(rows, 1):
        try:
            item = normalize(row, source, market)
        except ValueError as exc:
            raise ValueError(f"{source} row {n}: {exc}") from exc
        phrase = key(item["query"])
        if phrase in seen:
            raise ValueError(f"Duplicate query in {source} report: {phrase}")
        seen.add(phrase)
        clean.append(item)
    return {"source":source, "market":market.strip(), "as_of":as_of,
            "period":PERIOD[source], "rows":clean}


def index_reports(reports):
    if not isinstance(reports, list):
        raise ValueError("Expected reports as a list")
    index, sources, markets = {}, set(), set()
    for report in reports:
        if not isinstance(report, dict) or set(report) - {"source","market","as_of","period","rows"}:
            raise ValueError("Unexpected report format")
        group = prepare(*(report.get(k) for k in ("source","market","as_of","rows")))
        source = group["source"]
        if source in sources:
            raise ValueError("Use one snapshot per source. Compare different dates or markets separately")
        sources.add(source)
        market = key(group["market"])
        if market != "unspecified":
            markets.add(market)
        if len(markets) > 1:
            raise ValueError("Analyze different markets separately or use consistent country codes")
        if report.get("period", group["period"]) != group["period"]:
            raise ValueError(f"Unexpected time period for {source}")
        rows = group.pop("rows")
        for item in rows:
            index.setdefault(key(item["query"]), {})[source] = {**group, **item}
    return index


def read_file(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        if path.suffix.lower() == ".json":
            return json.load(f)
        reader = csv.DictReader(f, strict=True)
        if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
            raise ValueError("Duplicate CSV headers")
        rows = list(reader)
        if any(None in row.values() for row in rows):
            raise ValueError("Incomplete CSV row")
        return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, choices=PERIOD)
    parser.add_argument("--market", required=True, help="Scope shown in report, or unspecified")
    parser.add_argument("--as-of", required=True, help="Date of observation in YYYY-MM-DD")
    parser.add_argument("file", type=Path, help="UTF-8 CSV or JSON rows")
    args = parser.parse_args()
    try:
        result = prepare(args.source, args.market, args.as_of, read_file(args.file))
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, csv.Error) as exc:
        sys.exit(str(exc))
