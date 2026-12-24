import pandas as pd

from src.transform import PERCENTAGE_COLUMNS, STATE_TO_REGION


REQUIRED_COLUMNS = {
    "index", "state", "year", "name", "type",
    "city", "county", "district", "enroll",
    "mmr", "overall", "xmed", "xper", "xrel",
    "lat", "lng", "region", "total_exemption",
    "source_file"
}

RECORD_KEY = ["state", "index"]


def validate(df: pd.DataFrame) -> None:
    """Validate schema, record integrity, and numerical ranges."""

    # Schema validation
    missing_columns = REQUIRED_COLUMNS - set(df.columns)

    if missing_columns:
        raise ValueError(f"Missing columns: {missing_columns}")

    if df.empty:
        raise ValueError("Dataset is empty")

    # Validate required fields
    required_fields = RECORD_KEY + ["name", "region", "source_file"]

    if df[required_fields].isna().any().any():
        raise ValueError("Missing values in required fields")

    # Validate composite key uniqueness
    if df.duplicated(subset=RECORD_KEY).any():
        raise ValueError("Duplicate record identifiers detected")

    # Validate expected geographic coverage
    expected_states = set(STATE_TO_REGION)
    actual_states = set(df["state"].unique())

    if actual_states != expected_states:
        raise ValueError(
            f"Unexpected state coverage. "
            f"Missing: {expected_states - actual_states}, "
            f"Unexpected: {actual_states - expected_states}"
        )

    # Validate numeric data types
    for col in PERCENTAGE_COLUMNS + ["enroll", "lat", "lng", "index"]:
        if not pd.api.types.is_numeric_dtype(df[col]):
            raise TypeError(f"Expected numeric column: {col}")

    # Validate observed vaccination and exemption percentages
    for col in PERCENTAGE_COLUMNS:
        invalid = df[col].dropna().between(0, 100) == False

        if invalid.any():
            raise ValueError(
                f"{col}: {invalid.sum()} out-of-range percentages"
            )

    # Validate enrollment without excluding small schools
    if (df["enroll"].dropna() < 0).any():
        raise ValueError("Negative enrollment values detected")

    # Validate coordinate ranges
    if not df["lat"].dropna().between(-90, 90).all():
        raise ValueError("Invalid latitude")

    if not df["lng"].dropna().between(-180, 180).all():
        raise ValueError("Invalid longitude")


def generate_quality_report(df: pd.DataFrame) -> pd.DataFrame:
    """Summarize column types, completeness, and cardinality."""

    return pd.DataFrame({
        "data_type": df.dtypes.astype(str),
        "non_missing": df.notna().sum(),
        "missing": df.isna().sum(),
        "missing_pct": (df.isna().mean() * 100).round(2),
        "unique_values": df.nunique()
    })

def validate_source_coverage(
    df: pd.DataFrame,
    source: pd.DataFrame
) -> dict:
    """Confirm reconstruction preserves all original record identifiers."""

    original_keys = source[RECORD_KEY].copy()
    original_keys["index"] = pd.to_numeric(
        original_keys["index"], errors="raise"
    ).astype("Int64")

    original_keys["state"] = original_keys["state"].str.strip()

    if original_keys.isna().any().any():
        raise ValueError("Missing identifiers in consolidated source")

    original_keys = original_keys.drop_duplicates()

    reconstructed_keys = df[RECORD_KEY]

    coverage = original_keys.merge(
        reconstructed_keys,
        on=RECORD_KEY,
        how="outer",
        indicator=True,
        validate="one_to_one"
    )

    if not coverage["_merge"].eq("both").all():
        raise ValueError("Source reconciliation failed")

    return {
        "original_records": len(source),
        "unique_source_keys": len(original_keys),
        "redundant_source_records": len(source) - len(original_keys),
        "matched_keys": len(coverage)
    }