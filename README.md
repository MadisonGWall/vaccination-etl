# U.S. Vaccination ETL Pipeline
[![Pipeline CI](https://github.com/MadisonGWall/vaccination-etl/actions/workflows/ci.yml/badge.svg)](https://github.com/MadisonGWall/vaccination-etl/actions/workflows/ci.yml)

**Reconstructing a public health dataset, validating record integrity, and building a reusable Python and SQL pipeline.**

Python · pandas · DuckDB · SQL · pytest · R

## Project overview

During a statistical analysis of school-level vaccination data, I noticed that several schools appeared multiple times in the consolidated dataset. Given my previous experience working with geographic data, I suspected that multiple geographic matches might be associated with the same school record. I investigated whether the repeated observations contained different vaccination information or simply different coordinates.

The consolidated file contained 66,113 rows but only 46,411 distinct `(state, index)` identifiers. Exact-row deduplication identified just 706 redundant rows. Excluding latitude and longitude from the comparison identified 19,702 redundant rows, meaning that exact-row deduplication alone would have missed 96.4% of the redundancy. This pattern is consistent with a one-to-many geographic matching issue, although the precise upstream cause has not been established.

Rather than arbitrarily selecting one of the consolidated records, I reconstructed the dataset from 31 individual state CSVs and recovered Virginia's records from the consolidated file. I then reconciled the original and reconstructed identifiers to confirm that all distinct source records were retained.

This project extends the original R preprocessing workflow into a modular Python ETL pipeline with automated data validation, relational database loading, source reconciliation, and execution reporting.

## Key results

| Metric | Result |
| --- | ---: |
| Consolidated source records | 66,113 |
| Redundant source records resolved | 19,702 (29.8%) |
| Redundancy missed by exact-row deduplication | 96.4% |
| Unique source identifiers retained | 100% (46,411 of 46,411) |
| Validated records loaded | 46,411 across 32 states |
| Duplicate record identifiers after reconstruction | 0 |
| Records eligible for the original analysis | 30,853 across 25 states |
| Automated tests | 8 passed |
| Observed local execution time | 0.82–0.86 seconds across two runs |

The runtime reflects two local executions of this dataset, not a comparative performance benchmark.

## Pipeline architecture

```mermaid
flowchart TD
    A[31 individual state CSVs] --> C[Extract and reconstruct]
    B[Consolidated file: Virginia records] --> C
    C --> D[Transform and standardize]
    D --> E[Validate and reconcile source identifiers]
    E --> F[Load DuckDB]
    F --> G[Analytical SQL view]
    H[Consolidated file: reference keys] --> E
    F --> I[Verify loaded records]
    I --> J[Quality report and execution summary]
```

| Stage | Implementation |
| --- | --- |
| Extract | Dynamically discover and load state CSVs, standardize inconsistent schemas and missing-value markers, and retain the originating filename. |
| Transform | Convert numeric fields, handle documented malformed values, normalize school names, preserve county and district independently, assign project-specific regions, and calculate reported exemptions. |
| Validate | Check required columns, identifier uniqueness, required fields, numeric types, geographic coverage, permissible ranges, and source-key reconciliation. |
| Load | Build a new DuckDB database with explicit schemas and constraints, preserve the full validated dataset, and expose the original analytical population through a SQL view. |
| Orchestrate | Execute all stages through one command, verify loaded row counts, log warnings and failures, and produce machine-readable reports. |

### Repository structure

```text
vaccination-etl/
├── data/
│   ├── states/                 # Individual state CSVs
│   ├── measles_schools.csv      # Consolidated source
│   └── measles_clean.csv        # Historical R output for migration validation
├── src/
│   ├── extract.py
│   ├── transform.py
│   ├── validate.py
│   ├── load.py
│   └── pipeline.py
├── tests/
│   └── test_pipeline.py
├── outputs/                    # Generated pipeline outputs
├── migration.ipynb             # Investigation and migration validation
├── requirements.txt
└── README.md
```

The original R preprocessing script is retained as a historical reference alongside the notebook.

## Data modeling

I separated descriptive school attributes from vaccination measurements to make the distinction between entities and observations explicit. The current dataset has one record per `(state, index)` source identifier, so the relationship between these tables is one-to-one for this release. These identifiers are not assumed to identify the same school across future reporting years.

| Database object | Purpose |
| --- | --- |
| `dim_school` | School name, type, geographic attributes, project-specific region, and source filename. |
| `fact_vaccination` | Reporting year, enrollment, vaccination rates, exemption rates, and derived reported exemption sum. |
| `vaccination_eligible` | Joins both tables and returns records with reported enrollment of at least 20, matching the original analysis's selection rule. |

Both tables use `(state, index)` as a composite primary key. The fact table references the dimension through a foreign key. This enforces referential integrity; the separation is a modeling choice, not a demonstrated storage or performance optimization.

I moved the enrollment threshold into a SQL view rather than removing records from the cleaned database. The original filter excluded 10,978 records with missing enrollment and 4,580 with enrollment below 20, reducing coverage from 32 states to 25. Keeping these records makes the underlying dataset available for other analytical questions.

## Data quality safeguards

- **Record integrity:** Reconcile distinct source identifiers against reconstructed identifiers using an outer join, rejecting missing or unexpected keys. Validate composite key uniqueness before loading.
- **Schema and domain validation:** Require expected columns and numeric types, validate observed vaccination and exemption percentages between 0 and 100, and check enrollment and coordinate ranges.
- **Missing-value handling:** Preserve unknown values rather than assume they equal zero. Three Boolean religious exemption entries were treated as unknown rather than interpreted as percentages. Malformed coordinates were retained as missing values rather than guessed or re-geocoded.
- **Known source anomaly:** Full-dataset validation identified a personal exemption rate of 169.23% in a Washington record with enrollment of 13. The original enrollment filter had excluded this record. The pipeline logs a targeted correction to NULL while preserving the rest of the record.
- **Geographic fidelity:** Preserve county and district as separate attributes instead of using one to fill the other. Coordinate range checks do not establish that a location is geographically accurate.
- **Source lineage:** Track `source_file`, `state`, and `index` so unexpected records can be traced back to their input files.
- **Migration validation:** Compare Python output against the original R output and verify retention of all 30,853 historical analytical identifiers. Intentional differences include missing-value handling and geographic attributes; small numerical precision differences are treated with tolerance during migration comparison.

The `total_exemption` field sums available exemption categories and is missing when all three categories are unknown. A partially reported sum may be incomplete and should not be interpreted as a verified total. Reporting coverage differs by state; the pipeline does not assign missing vaccination or exemption percentages to zero or substitute overall vaccination rates for MMR-specific rates.

## Getting started

From the project root, with the source files in the structure above:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Run the complete pipeline:

```bash
python -m src.pipeline
```

The pipeline performs a full refresh, building a replacement database before publishing it. Two consecutive local executions produced the same validated, reconciled, and eligible record counts. The implementation does not perform incremental ingestion.

Query the resulting database from Python:

```python
import duckdb

with duckdb.connect("outputs/vaccinations.duckdb", read_only=True) as con:
    print(con.execute("""
        SELECT state, COUNT(*) AS eligible_records
        FROM vaccination_eligible
        GROUP BY state
        ORDER BY eligible_records DESC
    """).df())
```

The view is a reusable SQL query, not an additional stored copy of the data. Query the underlying tables to work with the full reconstructed dataset.

## Automated testing

Run the test suite from the project root:

```bash
python -m pytest -q
```

Observed result during development:

```text
8 passed
```

The automated tests complement the runtime validation checks; a successful execution does not imply that all source data is complete or geographically correct.

## Outputs

| Output | Description |
| --- | --- |
| `outputs/vaccinations.duckdb` | Local relational database containing the dimension, fact table, and analytical view. |
| `outputs/data_quality.csv` | Column-level data types, missing and non-missing counts, missing percentages, and cardinality for the full cleaned dataset. |
| `outputs/pipeline.log` | Timestamped messages, transformation warnings, validation status, and execution failures from the latest run. |
| `outputs/run_summary.json` | Latest successful execution summary: original records, unique keys, redundant rows, matched keys, loaded and eligible counts, state and source coverage, timestamp, and runtime. |

The database and logs can be regenerated locally using the pipeline command.

## Data sources and project background

The original vaccination dataset was compiled by The Wall Street Journal using information from state education and health departments, the National Center for Education Statistics (NCES), and the Centers for Disease Control and Prevention (CDC).

- Wall Street Journal. (2020). U.S. Measles Vaccination Data.

While developing a statistical analysis of school vaccination data at Duke University, I identified a record integrity issue that conventional deduplication would have largely missed. Drawing on my previous experience working with geographic data, I investigated the discrepancies, reconstructed the dataset from individual state sources, and developed the original preprocessing workflow in R.

I later revisited this work independently, migrating my original implementation into a reusable Python and SQL ETL pipeline. This project focuses on data integrity, automated validation, source reconciliation, relational data modeling, and reproducible pipeline development rather than the original statistical analysis.
