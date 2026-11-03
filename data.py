"""Loading and preparing the data used by the visualizations."""

import json
from pathlib import Path

import pandas as pd


RARITY_TYPES = ["Basic", "Common", "Uncommon", "Rare", "Special", "Curse"]


def load_data(data_dir=None):
    """Load comparison counts and card metadata from the data directory."""
    if data_dir is None:
        data_dir = Path(__file__).resolve().parent.parent
    else:
        data_dir = Path(data_dir)

    with (data_dir / "comparison_counts.json").open() as file:
        comparison_counts = pd.DataFrame(json.load(file))

    with (data_dir / "carddatabase.json").open() as file:
        card_data = pd.DataFrame(json.load(file))

    cards = pd.DataFrame(card_data, columns=["name", "color", "rarity"])
    upgraded = cards.copy()
    upgraded["name"] = upgraded["name"] + "+1"
    cards = pd.concat([cards, upgraded], ignore_index=True)
    cards["rarity"] = cards["rarity"].astype("category")
    cards["rarity"] = cards["rarity"].cat.set_categories(
        RARITY_TYPES, ordered=True
    )
    cards = cards.sort_values(["rarity", "name"])

    
    return comparison_counts, cards, pd.unique(cards["name"]).tolist(), card_data, pd.read_json(data_dir / "mock_data.json"), pd.read_json(data_dir / "card_changes.json", orient="records")


def load_run_performance_data(data_dir=None):
    """Load the performance measures needed by the character comparison chart."""
    if data_dir is None:
        data_dir = Path(__file__).resolve().parent.parent
    else:
        data_dir = Path(data_dir)

    performance_rows = []
    for run_file in sorted((data_dir / "Run data").glob("**/*.json")):
        if not run_file.is_file():
            continue
        with run_file.open() as file:
            performance_rows.extend(
                item["event"]
                for item in json.load(file)
                if "event" in item
            )

    columns = [
        "character_chosen",
        "floor_reached",
        "score",
        "victory",
        "ascension_level",
        "build_version",
    ]
    return pd.DataFrame(performance_rows, columns=columns)
