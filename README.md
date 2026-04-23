# NYC Stabilization Unit Counts

Liberate NYC DOF tax documents to a machine-readable format — building-level
rent stabilization unit counts extracted from property tax bills.

This fork extends the pipeline through **2025** and modernizes it for Python 3.

## History

| Contributor | Coverage | Notes |
|-------------|----------|-------|
| [John Krauss](https://github.com/talos/nyc-stabilization-unit-counts) (original) | 2007-2017 | Created the pipeline. Python 2. |
| [Paul Salama](https://github.com/paulsalama/nyc-stabilization-unit-counts/tree/2020-update) | 2007-2020 | Updated for George Janes' CB2 report. New DOF URL, 2019-2020 bill format. |
| This fork | 2007-2025 | Python 3, fixed NPV endpoint, 2022+ bill format, Python-based aggregator. |

See the original presentation on [why this exists](http://blog.johnkrauss.com/betanyc-stabilization-presentation/#0).

## Installation

You'll need the following:

- Linux, BSD, or macOS (or [Windows Subsystem for Linux](https://docs.microsoft.com/en-us/windows/wsl/install-win10))
- Python 3.8+
- `pdftotext` (from Poppler)

On Debian/Ubuntu:

    sudo apt-get install python3 python3-pip python3-venv poppler-utils

If pip can't find a pre-built wheel for `lxml` on your platform, you'll also
need the C build dependencies:

    sudo apt-get install build-essential libxml2-dev libxslt1-dev

On Mac (with Homebrew):

    brew install python poppler mdbtools

(`mdbtools` is only needed if you use `get_bbls.sh` to extract BBL lists from
HCR's Access database files.)

Then create a virtualenv and install the Python dependencies:

    python3 -m venv .env
    source .env/bin/activate
    pip install -r requirements.txt

## Quick Start

The pipeline has three steps: **download** tax bill PDFs → **parse** them into
a CSV → **aggregate** into a per-BBL, per-year crosstab.

### 1. Prepare a BBL list

Create a file with one 10-digit BBL per line (borough + block + lot):

    1005870029
    1005870030
    ...

You can generate this from [PLUTO](https://www.nyc.gov/site/planning/data-maps/open-data.page)
by filtering for your borough/community district and buildings with 6+ residential units.

### 2. Download tax bills

    python download_direct.py 20240601 SOA ./input/bbls.csv > download.log 2>&1 &

Arguments: `YYYYMMDD` billing date, document type (`SOA` for tax bills, `NPV`
for Notice of Property Value, `TAR` for Tentative Assessment Roll), and path
to the BBL list.

Available billing periods are defined in `PERIODS` in `download_direct.py`.

_More specific example:_

    python download_direct.py 20240601 SOA ./input/MN_bbls.csv > ./output/log$(date +"%Y%m%d_%H.%M.%S").log 2>&1

**Important:** The DOF endpoint uses `NPV` (not `NOPV`) as the document type
code for Notice of Property Value. The older `NOPV` code no longer works since
DOF migrated from `nycprop.nyc.gov` to `a836-edms.nyc.gov`.

### 3. Parse into CSV

You'll probably want to background this too, as it takes a while.

    python parse.py ./data/ > parsed.csv 2> parse.log

### 4. Aggregate into crosstab

**Option A — Python (no database required):**

    python aggregate_rs.py parsed.csv > crosstab.csv

Produces a simple BBL × year crosstab of RS unit counts with summary
statistics on stderr.

**Option B — PostgreSQL (full enrichment):**

For the full enriched dataset with PLUTO spatial data, DHCR registration
cross-references, abatement tracking, and imputed missing years, you should
have [docker4data](http://dockerfordata.com) installed and set up. Then:

    ./reparse.sh

This imports the data into docker4data's postgres and runs
`cross-tab-rs-counts.sql`. See [SQL Pipeline Output](#sql-pipeline-output)
for details.

### Alternative: download by address

You can also download all documents for a single address:

    python download.py <house no> '<street name with suffix>' <borough number>

Make sure to put the street name in single quotes.

Or for multiple addresses, create a tab-separated file (`addresses.tsv`)
with house number, street name with suffix, and borough number:

    python download.py /path/to/addresses.tsv >/path/to/log.txt 2>&1 &

## Data Usage

You can see all data from the original pipeline [here](http://www.taxbills.nyc/).

Downloading is complete.  This means all 6+ unit buildings, in addition to all
buildings on DHCR's stabilized buildings list, are available and parsed.

Folder scheme for bills: `data/<borough>/<block>/<lot>/`

All PDFs are converted to their textual representations in the same folder.

## What Changed in This Fork

### Bug fix: NOPV → NPV

The DOF document management system (`a836-edms.nyc.gov`) uses `NPV` as the
`stmtType` parameter for Notice of Property Value documents. The previous code
used `NOPV`, which worked on the older `nycprop.nyc.gov` endpoint but silently
fails on the current one. All `NOPV` references have been updated to `NPV`.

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

## Parsed CSV Structure

| bbl    | activityThrough | section | key  | dueDate | activityDate | value | meta | apts |
| ------ | --------------- | ------- | ---- | ------- | ------------ | ----- | ---- | ---- |
| BIGINT | DATE            | TEXT    | TEXT | DATE    | DATE         | TEXT  | TEXT | INT  |

Since so much disparate information is recorded in tax bills, this raw output
is something like a key-value store, with additional metadata to identify what
building and tax period the data applies to.

* __bbl__: Lot identifier (10-digit borough + block + lot).
* __activityThrough__: Date of the tax bill.
* __section__: The section of the bill in which the charge appeared.  For
  example, `Previous Balance`, `Tax Year Charges Remaining`, `Current Charges`,
  etc.
* __key__: The type of data on this line.  For example, `Owner name`,
  `Housing-Rent stabilization`, `Health-Extermination`, etc.
* __dueDate__: If this is a charge, when it is due.  Not very accurate except
  for the rent stabilization lines.
* __activityDate__: If this is a payment, when it was made.  Not very accurate.
* __value__: The value of the line.  If the `key` was `Owner name` this would
  be their actual name; if it was `Health-Extermination` it would be the charge
  for the extermination, etc.
* __meta__: Additional metadata recorded on the line.  For rent stabilization,
  this is the registration number.  For some payments it is the bank that
  actually made the payment.
* __apts__: Only for rent stabilization lines, this is the stabilized unit
  count.

## SQL Pipeline Output

The SQL pipeline (`cross-tab-rs-counts.sql`) produces several enriched output
files. These descriptions are from the original Krauss pipeline; year ranges
will differ when run with newer data.

### Crosstab CSV with unit counts and abatements

Probably the most useful file for journalists or data-minded community
advocates. Row per possibly-stabilized building in NYC. Any building with 6
or more units as well as any building that was ever on HCR's own list of
stabilized buildings was scraped. Buildings are aggregated by BBL.

(For the original 2007-2014 column definitions and hosted data files, see the
[original repo](https://github.com/talos/nyc-stabilization-unit-counts).)

- __borough__: Borough of this lot.
- __ucbbl__: The BBL.
- __YYYYuc__: The unit count in that year.  Based off of the rent stabilization
  surcharge on tax bills.  The parser sums counts when a single tax bill
  includes multiple buildings, but is careful not to double-count if previous
  years' surcharges reappear.
- __YYYYest__: Whether or not this is an estimated unit count.  As registration
  is voluntary, it is common for a building to miss a year. See
  [Caveats](#caveats) below.
- __YYYYdhcr__: Whether the building appeared on DHCR's list that year. Blank
  if DHCR did not publish a list for that year.
- __YYYYabat__: Abatements and exemptions claimed on that year's tax bill.
  Includes 421a, J51, 420C (LIHTC), SCRIE, DRIE, and several others.
- __cd__: The community district, from PLUTO. All remaining columns are from
  PLUTO.
- __ct2010__: Census tract in 2010 census.
- __cb2010__: Census block in 2010 census.
- __council__: The city council district.
- __zipcode__: The zip code.
- __address__: An address for the lot, although it could have several.
- __ownername__: The name of the lot's owner. Oftentimes just an LLC.
- __numbldgs__: The number of buildings on the lot.
- __numfloors__: The approximate number of floors on the lot's buildings.
- __unitsres__: An approximate number of residential units.
- __unitstotal__: An approximate number of residential & commercial units.
- __yearbuilt__: An approximate year built, not particularly accurate.
- __condono__: The condo number, linking different lots into a single condo
  development.
- __lon__: The lot's centerpoint longitude.
- __lat__: The lot's centerpoint latitude.

### Long-format CSV (one row per year)

Same columns as above, but with a separate row for each year instead of
separate columns. More useful for time-based maps or statistical analysis
where year is a proper dimension.

### Changes summary

A summary of building changes over the observed period.

- __ucbbl__: The BBL.
- __unitstotal__: An estimate of the number of units in the building (greatest
  of PLUTO's `unitstotal`, `unitsres`, or the highest stabilized unit count
  ever recorded on tax bills).
- __unitsstab2007__: The number of stabilized units in 2007.
- __unitsstab2017__: The number of stabilized units in the last observed year.
- __diff__: The number of stabilized units gained or lost.
- __percentchange__: The percentage increase or loss.
- __j51__, __421a__, __scrie__, __drie__, __420c__: Start and end year of each
  abatement.
- *All remaining columns are from PLUTO as above.*

### Borough/CD summary tables

Simple breakdowns of changes over the observed period by borough and community
district.

### Estimates of income and expense

Every year, Finance estimates the earnings and expenses of rentals as part of
the assessment. For larger (10+ unit) buildings, these estimates are based upon
real earnings and expense data filed by the landlord.

- __bbl__: The BBL of the property
- __activityThrough__: The date of the bill.
- __key__: Whether this is an estimate of income or expense.
- __value__: The dollar amount of the estimate.

### Caveats

The combination of self-reporting stabilization counts and occasionally missing
tax bills means that a significant percentage of buildings miss reporting for
some years.

In order to compensate, all output files contain some *estimated* counts,
marked as such in the `YYYYest` columns. You can exclude these estimates in
your own aggregations by replacing those unit counts with 0.

If there is no stabilized unit count for a building that had one the previous
year, the previous year's number is used in any of the following cases:

* The bill without a unit count had a SCRIE or DRIE abatement, indicating the
  continued presence of regulated units.
* The bill without a unit count maintained the same abatements as the previous
  year (for example 421a or J51) indicating that restrictions mandating
  affordability remained in effect.
* The building appeared on HCR's stabilized building list for the year without
  a unit count, indicating that it was in fact still stabilized.

After working forwards through the years with the above criteria, they are
re-used going backwards. For example, if in 2008 a building reported no units,
but it had a SCRIE or DRIE abatement in effect, the count from 2009 will be
used if it is available.

## Licensing

__Parsed data__ is licensed [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/)
![CC BY-SA](https://licensebuttons.net/l/by-sa/3.0/88x31.png).  See
[DATALICENSE-CC-BY-SA.html](http://taxbills.nyc/DATALICENSE-CC-BY-SA.html) for details.

You are free to:

* Share — copy and redistribute the material in any medium or format
* Adapt — remix, transform, and build upon the material for any purpose, even
  commercially.

The licensor cannot revoke these freedoms as long as you follow the license
terms.

Under the following terms:

* Attribution — You must give appropriate credit, provide a link to the
  license, and indicate if changes were made. You may do so in any reasonable
  manner, but not in any way that suggests the licensor endorses you or your
  use.

* ShareAlike — If you remix, transform, or build upon the material, you must
  distribute your contributions under the same license as the original.

* No additional restrictions — You may not apply legal terms or technological
  measures that legally restrict others from doing anything the license
  permits.
