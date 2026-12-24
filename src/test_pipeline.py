from pathlib import Path

import duckdb
import pandas as pd
import pytest

from src.extract import extract
from src.transform import transform
from src.validate import validate, validate_source_coverage
from src.load import load


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def clean_data():
    return transform(extract(DATA_DIR))


def test_reconstruction(clean_data):
    assert len(clean_data) == 46411
    assert clean_data["state"].nunique() == 32


def test_source_reconciliation(clean_data):
    source = pd.read_csv(
        DATA_DIR / "measles_schools.csv",
        usecols=["state", "index"],
        dtype="string"
    )

    result = validate_source_coverage(clean_data, source)

    assert result["matched_keys"] == 46411
    assert result["redundant_source_records"] == 19702


def test_clean_data_passes_validation(clean_data):
    validate(clean_data)


def test_duplicate_key_rejected(clean_data):
    bad_data = pd.concat(
        [clean_data, clean_data.iloc[[0]]],
        ignore_index=True
    )

    with pytest.raises(ValueError, match="Duplicate"):
        validate(bad_data)


def test_missing_lineage_rejected(clean_data):
    bad_data = clean_data.copy()
    bad_data.loc[bad_data.index[0], "source_file"] = pd.NA

    with pytest.raises(ValueError, match="Missing"):
        validate(bad_data)


def test_invalid_percentage_rejected(clean_data):
    bad_data = clean_data.copy()
    bad_data.loc[bad_data.index[0], "mmr"] = 150

    with pytest.raises(ValueError, match="out-of-range"):
        validate(bad_data)


def test_known_anomaly_corrected(clean_data):
    record = clean_data.loc[
        (clean_data["state"] == "Washington") &
        (clean_data["index"] == 668)
    ]

    assert len(record) == 1
    assert record["xper"].isna().all()
    assert record["enroll"].iloc[0] == 13


def test_database_reload(clean_data, tmp_path):
    db_path = tmp_path / "test.duckdb"

    # Run loading twice to verify repeatability
    load(clean_data, db_path)
    load(clean_data, db_path)

    with duckdb.connect(str(db_path), read_only=True) as con:

        assert con.execute(
            "SELECT COUNT(*) FROM dim_school"
        ).fetchone()[0] == 46411

        assert con.execute(
            "SELECT COUNT(*) FROM fact_vaccination"
        ).fetchone()[0] == 46411

        assert con.execute(
            "SELECT COUNT(*) FROM vaccination_eligible"
        ).fetchone()[0] == 30853