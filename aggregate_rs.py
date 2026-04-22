#!/usr/bin/env python3
"""
Aggregate parsed RS unit counts into per-BBL, per-year crosstab CSV.

Lightweight alternative to cross-tab-rs-counts.sql that requires no
PostgreSQL — just Python and the parsed CSV from parse.py.

Input:  parsed CSV on stdin or as first argument (output of parse.py)
Output: crosstab CSV to stdout, summary to stderr

Usage:
    python parse.py data/ > parsed.csv
    python aggregate_rs.py parsed.csv > crosstab.csv
    python aggregate_rs.py < parsed.csv > crosstab.csv
"""

import csv
import sys
from collections import defaultdict


def load_rs_data(stream):
    """Load RS rows from parsed CSV, deduplicate, return per-BBL per-year apt counts.

    Uses activityThrough year (bill date) to match the convention used by
    George Janes and the original Krauss pipeline.
    """
    bbl_year_apts = defaultdict(lambda: defaultdict(int))
    seen = set()

    reader = csv.DictReader(stream)
    for row in reader:
        if row["apts"] and "rent stabilization" in (row["key"] or "").lower():
            at = row.get("activityThrough", "")
            if not at or not at[0].isdigit():
                continue
            year = at[:4]
            bbl = row["bbl"]
            apts = int(row["apts"])
            meta = row.get("meta", "")

            dedup_key = (bbl, year, meta, apts)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)

            bbl_year_apts[bbl][year] += apts

    return bbl_year_apts


def write_crosstab(bbl_year_apts, out):
    """Write per-BBL, per-year crosstab CSV to out."""
    all_years = sorted({y for years in bbl_year_apts.values() for y in years})

    writer = csv.writer(out)
    writer.writerow(["bbl"] + all_years)
    for bbl in sorted(bbl_year_apts):
        row = [bbl] + [bbl_year_apts[bbl].get(y, "") for y in all_years]
        writer.writerow(row)

    return all_years


def print_summary(bbl_year_apts, all_years):
    """Print year-over-year gain/loss summary to stderr."""
    for i, year in enumerate(all_years):
        n_buildings = sum(1 for bbl in bbl_year_apts if bbl_year_apts[bbl].get(year, 0) > 0)
        total = sum(bbl_year_apts[bbl].get(year, 0) for bbl in bbl_year_apts)
        print(f"  {year}: {n_buildings} buildings, {total:,} RS units", file=sys.stderr)

    if len(all_years) >= 2:
        first, last = all_years[0], all_years[-1]
        first_total = sum(bbl_year_apts[bbl].get(first, 0) for bbl in bbl_year_apts)
        last_total = sum(bbl_year_apts[bbl].get(last, 0) for bbl in bbl_year_apts)
        print(f"\n  Net change {first}-{last}: {last_total - first_total:+,d} RS units",
              file=sys.stderr)


def main():
    if len(sys.argv) > 1:
        with open(sys.argv[1], "r") as f:
            bbl_year_apts = load_rs_data(f)
    else:
        bbl_year_apts = load_rs_data(sys.stdin)

    print(f"Loaded {len(bbl_year_apts)} BBLs with RS data", file=sys.stderr)
    all_years = write_crosstab(bbl_year_apts, sys.stdout)
    print_summary(bbl_year_apts, all_years)


if __name__ == "__main__":
    main()
