import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

from src.extract import extract
from src.transform import transform
from src.validate import (
    validate,
    validate_source_coverage,
    generate_quality_report
)
from src.load import load


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "outputs"
DB_PATH = OUTPUT_DIR / "vaccinations.duckdb"


def main():
    """Execute the vaccination ETL pipeline."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(
                OUTPUT_DIR / "pipeline.log", mode="w"
            )
        ]
    )

    logger = logging.getLogger(__name__)
    start = time.perf_counter()

    try:
        logger.info("Starting vaccination ETL pipeline")

        # Extract
        raw = extract(DATA_DIR)
        logger.info("Extracted %d records", len(raw))

        # Transform
        clean = transform(raw)
        logger.info("Transformed %d records", len(clean))

        # Validate
        validate(clean)

        source = pd.read_csv(
            DATA_DIR / "measles_schools.csv",
            usecols=["state", "index"],
            dtype="string"
        )

        reconciliation = validate_source_coverage(clean, source)

        logger.info("All data quality checks passed")
        logger.info("Source reconciliation passed")

        # Load
        load(clean, DB_PATH)
        logger.info("Database created successfully")

        # Verify loaded records
        with duckdb.connect(
            str(DB_PATH), read_only=True
        ) as con:

            school_count = con.execute(
                "SELECT COUNT(*) FROM dim_school"
            ).fetchone()[0]

            fact_count = con.execute(
                "SELECT COUNT(*) FROM fact_vaccination"
            ).fetchone()[0]

            eligible_count = con.execute(
                "SELECT COUNT(*) FROM vaccination_eligible"
            ).fetchone()[0]

        if school_count != len(clean) or fact_count != len(clean):
            raise ValueError("Database row counts do not match")

        if eligible_count != int(clean["enroll"].ge(20).sum()):
            raise ValueError("Analytical view row count does not match")

        # Generate column-level quality report
        quality_report = generate_quality_report(clean)

        quality_report.to_csv(
            OUTPUT_DIR / "data_quality.csv",
            index_label="column"
        )

        # Generate pipeline execution summary
        summary = {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **reconciliation,
            "records_loaded": school_count,
            "eligible_records": eligible_count,
            "states": int(clean["state"].nunique()),
            "source_files": int(clean["source_file"].nunique()),
            "execution_seconds": round(time.perf_counter() - start, 2)
        }

        with open(OUTPUT_DIR / "run_summary.json", "w") as file:
            json.dump(summary, file, indent=4)

        logger.info("Pipeline completed successfully")
        logger.info("Execution summary: %s", summary)

    except Exception:
        logger.exception("Pipeline failed")
        raise


if __name__ == "__main__":
    main()