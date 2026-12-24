from pathlib import Path
import pandas as pd


EXTRA_NA = {
    "california.csv": ["#N/A"],
    "minnesota.csv": ["#N/A"],
    "northCarolina.csv": ["#N/A"],
    "montana.csv": ["#REF!"],
    "newJersey.csv": ["#N/A"]
}

COLUMN_MAPPING = {
    "enrollment": "enroll",
    "overal": "overall"
}


def load_state_file(file: Path) -> pd.DataFrame:
    """Load and standardize an individual state dataset."""

    df = pd.read_csv(
        file,
        dtype="string",
        keep_default_na=False,
        na_values=["", "NA"] + EXTRA_NA.get(file.name, [])
    )

    df = df.apply(lambda col: col.str.strip())
    df = df.rename(columns=COLUMN_MAPPING)
    df = df.drop(columns=["matcher"], errors="ignore")

    df["source_file"] = file.name

    return df


def extract(data_dir: Path) -> pd.DataFrame:
    """Reconstruct the dataset from individual state sources."""

    state_files = sorted((data_dir / "states").glob("*.csv"))

    if not state_files:
        raise FileNotFoundError("No state CSV files found")

    state_dataframes = [
        load_state_file(file)
        for file in state_files
    ]

    # Virginia is available through the consolidated dataset
    combined_source = pd.read_csv(
        data_dir / "measles_schools.csv",
        dtype="string",
        keep_default_na=False,
        na_values=["", "NA", "#N/A", "#REF!"]
    )

    virginia = combined_source.loc[
        combined_source["state"] == "Virginia"
    ].copy()

    virginia["source_file"] = "measles_schools.csv"

    state_dataframes.append(virginia)

    return pd.concat(state_dataframes, ignore_index=True)