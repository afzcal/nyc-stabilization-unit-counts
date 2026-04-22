# NYC Stabilization Unit Counts

Liberate NYC DOF tax documents to a machine-readable format — building-level
rent stabilization unit counts extracted from property tax bills.

This fork extends the pipeline through **2025** and modernizes it for Python 3.

## History

| Contributor | Coverage | Notes |
|-------------|----------|-------|
| [John Krauss](https://github.com/talos/nyc-stabilization-unit-counts) (original) | 2007-2017 | Created the pipeline. Python 2. |
| [Paul Salama](https://github.com/paulsalama/nyc-stabilization-unit-counts/tree/2020-update) | 2007-2020 | Updated for George Janes' CB2 report. New DOF URL, 2019-2020 bill format. |
| This fork | 2007-2025 | Python 3, fixed NPV endpoint, 2022+ bill format, concurrent downloader. |

See the original presentation on [why this exists](http://blog.johnkrauss.com/betanyc-stabilization-presentation/#0).

__Parsed data__ is licensed [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/)
![CC BY-SA](https://licensebuttons.net/l/by-sa/3.0/88x31.png).  See
[DATALICENSE-CC-BY-SA.html](DATALICENSE-CC-BY-SA.html) for details.

## Quick Start

The pipeline has three steps: **download** tax bill PDFs → **parse** them into
a CSV → **aggregate** into a per-BBL, per-year crosstab.

### Requirements

- Python 3.8+
- `pdftotext` (from Poppler: `brew install poppler` on Mac, `apt install poppler-utils` on Debian)
- `pip install python-dateutil`

### 1. Prepare a BBL list

Create a file with one 10-digit BBL per line (borough + block + lot):

```
1005870029
1005870030
...
```

You can generate this from [PLUTO](https://www.nyc.gov/site/planning/data-maps/open-data.page)
by filtering for your borough/community district and buildings with 6+ residential units.

### 2. Download tax bills

Download a specific billing period for all BBLs:

```bash
python download_direct.py 20240601 SOA ./input/bbls.csv > download.log 2>&1 &
```

Arguments: `YYYYMMDD` billing date, document type (`SOA` for tax bills, `NPV`
for Notice of Property Value, `TAR` for Tentative Assessment Roll), and a path
to the BBL list.

Available billing periods are defined in `PERIODS` in `download_direct.py`.

**Important:** The DOF endpoint uses `NPV` (not `NOPV`) as the document type
code for Notice of Property Value. The older `NOPV` code no longer works since
DOF migrated from `nycprop.nyc.gov` to `a836-edms.nyc.gov`.

### 3. Parse into CSV

```bash
python parse.py ./data/ > parsed.csv 2> parse.log
```

This converts PDFs to text via `pdftotext` and extracts structured data
including rent stabilization unit counts, owner names, abatements, and more.

### 4. Aggregate into crosstab

**Option A — Python (no database required):**

```bash
python aggregate_rs.py parsed.csv > crosstab.csv
```

Produces a simple BBL × year crosstab of RS unit counts. Summary statistics
are printed to stderr.

**Option B — PostgreSQL (full enrichment):**

For the full enriched dataset with PLUTO spatial data, DHCR registration
cross-references, abatement tracking, and imputed missing years:

```bash
./reparse.sh
```

This imports the data into PostgreSQL and runs `cross-tab-rs-counts.sql`.
See the SQL file for details on the enrichment pipeline.

## What Changed in This Fork

### Bug fix: NOPV → NPV

The DOF document management system (`a836-edms.nyc.gov`) uses `NPV` as the
`stmtType` parameter for Notice of Property Value documents. The previous code
used `NOPV`, which worked on the older `nycprop.nyc.gov` endpoint but silently
fails on the current one (returns empty/error responses). All `NOPV` references
have been updated to `NPV`.

### New billing periods (2021-2025)

Added SOA and NPV periods through 2025 in `download_direct.py`.

### Parser updates for 2019-2025 bill formats

The DOF has changed the tax bill text layout several times:

- **Pre-2019**: `Housing-Rent Stabilization` with one field layout
- **2019-2021**: `Rent Stabilization Fee- Chg` with different field positions
- **2022+**: `Rent Stabilization- Chg` with yet another layout

The parser now handles all three formats. Additional fixes:
- Graceful handling when the owner/address regex doesn't match newer bills
- Recognition of `Summary of Future Account Activity` section header (2024+)
- Additional form-feed markers for cleaner section boundary detection

### Python-based aggregator

`aggregate_rs.py` provides a lightweight path to get BBL × year RS unit count
crosstabs without standing up PostgreSQL. The existing SQL pipeline
(`cross-tab-rs-counts.sql`) is preserved for users who want the full enriched
dataset.

## CSV Structure

The parsed CSV has the following columns:

| bbl    | activityThrough | section | key  | dueDate | activityDate | value | meta | apts |
| ------ | --------------- | ------- | ---- | ------- | ------------ | ----- | ---- | ---- |
| BIGINT | DATE            | TEXT    | TEXT | DATE    | DATE         | TEXT  | TEXT | INT  |

- **bbl**: 10-digit lot identifier (borough + block + lot)
- **activityThrough**: Date of the tax bill
- **section**: Bill section where the charge appeared
- **key**: Data type (e.g., `Owner name`, `Housing-Rent Stabilization`)
- **dueDate**: When the charge is due
- **activityDate**: When a payment was made
- **value**: The value (name, dollar amount, etc.)
- **meta**: Additional metadata (registration number for RS lines)
- **apts**: Stabilized unit count (only for rent stabilization lines)

## Original Data Outputs

The SQL pipeline produces several output files documented below. These
descriptions are from the original Krauss pipeline for the 2007-2017 data;
year ranges will differ when run with newer data.

### Crosstab CSV with unit counts and abatements

Row per possibly-stabilized building in NYC with columns per year for unit
count, estimated flag, DHCR status, and abatements. See `cross-tab-rs-counts.sql`
for the full column definitions.

### Caveats

The combination of self-reporting stabilization counts and occasionally missing
tax bills means that a significant percentage of buildings miss reporting for
some years.

The SQL pipeline compensates with *estimated* counts (marked in `<YYYY>est`
columns). If there is no count for a building that had one the previous year,
the previous year's number is carried forward when:

* The bill had a SCRIE or DRIE abatement
* The bill maintained the same abatements as the previous year (e.g., 421a, J51)
* The building appeared on HCR's stabilized building list for that year

After working forwards, the same criteria are applied backwards.

## License

Parsed data: [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
