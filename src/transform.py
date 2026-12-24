import logging
import pandas as pd


logger = logging.getLogger(__name__)

NUMERIC_COLUMNS = [
    "index", "enroll", "mmr", "overall",
    "xmed", "xper", "xrel", "lat", "lng"
]

PERCENTAGE_COLUMNS = [
    "mmr", "overall", "xmed", "xper", "xrel"
]

EXEMPTION_COLUMNS = ["xmed", "xper", "xrel"]

REGIONS = {
    "Northeast": [
        "Connecticut", "Maine", "Massachusetts",
        "New Jersey", "New York", "Pennsylvania",
        "Rhode Island", "Vermont"
    ],
    "South": [
        "Arkansas", "Florida", "Missouri",
        "North Carolina", "Oklahoma", "Tennessee",
        "Texas", "Virginia"
    ],
    "Midwest": [
        "Illinois", "Iowa", "Michigan", "Minnesota",
        "North Dakota", "Ohio", "South Dakota", "Wisconsin"
    ],
    "West": [
        "Arizona", "California", "Colorado", "Idaho",
        "Montana", "Oregon", "Utah", "Washington"
    ]
}

STATE_TO_REGION = {
    state: region
    for region, states in REGIONS.items()
    for state in states
}


def convert_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Convert numeric fields and log malformed source values."""

    df = df.copy()

    for col in NUMERIC_COLUMNS:

        original = df[col]
        converted = pd.to_numeric(original, errors="coerce")

        invalid = original.notna() & converted.isna()

        if invalid.any():
            logger.warning(
                "%s: %d malformed values converted to NULL",
                col,
                invalid.sum()
            )

        df[col] = converted

    return df


def clean_school_names(names: pd.Series) -> pd.Series:
    """Standardize school names and remove common suffixes."""

    return (
        names.astype("string[python]")
        .str.title()
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .str.replace(r"\s+(School|Schoo|Sch\.|Sch)$", "", regex=True)
        .str.replace(r"(?<!&)\sSc$", "", regex=True)
        .str.replace(r"\s+(Elem|Elem\.)$", "", regex=True)
        .str.replace('"', "", regex=False)
    )


def transform(df: pd.DataFrame) -> pd.DataFrame:
    """Clean reconstructed records without applying analytical filters."""

    df = convert_numeric_columns(df)

    # Remove unused address field
    df = df.drop(columns=["address"])

    # Treat -1 percentages as unknown rather than valid rates
    for col in PERCENTAGE_COLUMNS:
        df[col] = df[col].replace(-1, pd.NA)

    invalid_xper = (
        (df["state"] == "Washington") &
        (df["index"] == 668) &
        (df["xper"] == 169.23)
    )

    if invalid_xper.any():
        logger.warning(
            "Washington record 668: invalid xper converted to NULL"
        )

        df.loc[invalid_xper, "xper"] = pd.NA
    
    # Standardize school names and cities
    df["name"] = clean_school_names(df["name"])

    df["city"] = df["city"].str.replace(
        r",\s*[A-Za-z]{2}$", "", regex=True
    )

    # Assign geographic regions
    df["region"] = df["state"].map(STATE_TO_REGION)

    # Sum available exemption rates
    df["total_exemption"] = df[EXEMPTION_COLUMNS].sum(
        axis=1,
        min_count=1
    )

    return (
        df.sort_values("state", kind="stable")
        .reset_index(drop=True)
    )