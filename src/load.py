from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import pandas as pd


def load(df: pd.DataFrame, db_path: Path) -> None:
    """Load validated data into a relational DuckDB database."""

    db_path.parent.mkdir(parents=True, exist_ok=True)

    # Build a new database before replacing the existing output
    with TemporaryDirectory(dir=db_path.parent) as temp_dir:

        temp_path = Path(temp_dir) / db_path.name

        with duckdb.connect(str(temp_path)) as con:

            con.register("clean_input", df)

            # School dimension
            con.execute("""
                CREATE TABLE dim_school (
                    state VARCHAR,
                    index BIGINT,
                    name VARCHAR NOT NULL,
                    type VARCHAR,
                    city VARCHAR,
                    county VARCHAR,
                    district VARCHAR,
                    region VARCHAR,
                    lat DOUBLE,
                    lng DOUBLE,
                    source_file VARCHAR NOT NULL,
                    PRIMARY KEY (state, index)
                )
            """)

            con.execute("""
                INSERT INTO dim_school
                SELECT
                    state, index, name, type, city,
                    county, district, region,
                    lat, lng, source_file
                FROM clean_input
            """)

            # Vaccination fact table
            con.execute("""
                CREATE TABLE fact_vaccination (
                    state VARCHAR,
                    index BIGINT,
                    year VARCHAR,
                    enroll DOUBLE,
                    mmr DOUBLE,
                    overall DOUBLE,
                    xmed DOUBLE,
                    xper DOUBLE,
                    xrel DOUBLE,
                    total_exemption DOUBLE,
                    PRIMARY KEY (state, index),
                    FOREIGN KEY (state, index)
                        REFERENCES dim_school(state, index)
                )
            """)

            con.execute("""
                INSERT INTO fact_vaccination
                SELECT
                    state, index, year, enroll, mmr,
                    overall, xmed, xper, xrel, total_exemption
                FROM clean_input
            """)

            # Analytical view
            con.execute("""
                CREATE VIEW vaccination_eligible AS
                SELECT
                    s.*,
                    f.year,
                    f.enroll,
                    f.mmr,
                    f.overall,
                    f.xmed,
                    f.xper,
                    f.xrel,
                    f.total_exemption
                FROM dim_school s
                JOIN fact_vaccination f
                    ON s.state = f.state
                    AND s.index = f.index
                WHERE f.enroll >= 20
            """)

        # Replace the published database only after successful loading
        temp_path.replace(db_path)