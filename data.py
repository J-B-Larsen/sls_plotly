"""Loading and preparing the data used by the visualizations."""

import json
from pathlib import Path

import pandas as pd


RARITY_TYPES = ["Basic", "Common", "Uncommon", "Rare", "Special", "Curse"]


def load_card_data(data_dir=None):
    """Load the card database and prepare the rarity ordering."""
    if data_dir is None:
        data_dir = Path(__file__).resolve().parent
    else:
        data_dir = Path(data_dir)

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
    
    return cards, pd.unique(cards["name"]).tolist(), card_data, 

def load_patch_notes(data_dir=None):
    """Load the card changes dataset."""
    if data_dir is None:
        data_dir = Path(__file__).resolve().parent
    else:
        data_dir = Path(data_dir)

    with (data_dir / "card_changes.json").open() as file:
        card_changes = pd.DataFrame(json.load(file))

    return card_changes

def load_data(data_dir=None):
    """Load the original small comparison dataset and card metadata."""
    if data_dir is None:
        data_dir = Path(__file__).resolve().parent
    else:
        data_dir = Path(data_dir)

    with (data_dir / "comparison_counts.json").open() as file:
        comparison_counts = pd.DataFrame(json.load(file))

    cards, rarity_sorted_list, card_data = load_card_data(data_dir)
    return comparison_counts, cards, rarity_sorted_list, card_data
