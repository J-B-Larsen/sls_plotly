"""Provide card statistics and comparisons from either data source."""

from pathlib import Path
from threading import Lock

import numpy as np
import pandas as pd

from sls_plotly.card_aggregate_store import CardAggregateStore
from sls_plotly.data import load_card_data, load_data, load_patch_notes
from sls_plotly.filtering import filter_data
import sls_plotly.constants as constants



def _character_name(name):
    """Convert names from the aggregate store to the UI's character names."""
    name = name.lower().replace("_", "").replace(" ", "")
    return "silent" if name == "thesilent" else name


class DataProvider:
    """Return the same card tables regardless of where they are stored."""

    def get_card_data(self):
        raise NotImplementedError

    def get_comparison_data(
        self, character, picked_upgrade, not_picked_upgrade, versions=None
    ):
        raise NotImplementedError

    def get_comparison_per_patch(self, character):
        raise NotImplementedError


class SmallDatasetProvider(DataProvider):
    """Use the original JSON files without changing their statistics."""

    def __init__(self):
        (
            self.comparison_counts,
            self.carddatabase,
            self.rarity_sorted_list,
            self.card_data,
        ) = load_data()
        self.patch_notes = load_patch_notes()

    def get_card_data(self):
        return self.carddatabase, self.rarity_sorted_list, self.card_data, self.patch_notes

    def get_comparison_data(
        self, character, picked_upgrade, not_picked_upgrade, versions=None
    ):
        return filter_data(
            self.comparison_counts, character, picked_upgrade, not_picked_upgrade
        )
    def get_comparison_per_patch(self, character="silent"):
        """Return card pick and win rates for every stored build version."""
        project_root = Path(__file__).resolve().parent.parent
        patch_data = pd.read_json(project_root / "mock_data.json")
        selected_character = _character_name(character)
        patch_data = patch_data[
            patch_data["character"].map(_character_name) == selected_character
        ]
        return patch_data


class FullDatasetProvider(DataProvider):
    """Query only the required arrays from the memory-mapped aggregate store."""

    def __init__(self, directory):
        self.store = CardAggregateStore(directory)
        self.carddatabase, self.rarity_sorted_list, self.metadata = load_card_data()
        self.patch_notes = load_patch_notes()
        self.metadata["color"] = self.metadata["color"].str.replace(
            "+1", "", regex=False
        )
        self.known_cards = set(zip(self.metadata["color"], self.metadata["name"]))
        self.characters = {
            _character_name(name): name for name in self.store.characters
        }
        self.pair_cache = {}
        self.patch_cache = {}
        self.cache_lock = Lock()
        self.card_data = None
        

    def get_card_data(self):
        if self.card_data is not None:
            return self.carddatabase, self.rarity_sorted_list, self.card_data,self.patch_notes

        statistics = {}
        array_names = [
            f"{pool}_{stat}"
            for pool in ("colored", "colorless")
            for stat in ("offered", "picked", "picked_win")
        ]

        for store_character in self.store.characters:
            character = _character_name(store_character)
            counts = self.store.aggregate_arrays(array_names, character=store_character)

            for pool, color in (("colored", character), ("colorless", "colorless")):
                for index, name in enumerate(self.store.card_names(store_character, pool)):
                    for upgrade in (0, 1):
                        card_name = name + "+1" if upgrade else name
                        key = (color, card_name)
                        if key not in self.known_cards:
                            continue

                        totals = statistics.setdefault(key, [0, 0, 0])
                        for offset, stat in enumerate(("offered", "picked", "picked_win")):
                            totals[offset] += int(
                                counts[f"{pool}_{stat}"][upgrade, index]
                            )

        self.card_data = self.metadata.copy()
        for index, row in self.card_data.iterrows():
            offered, picked, wins = statistics.get(
                (row["color"], row["name"]), (0, 0, 0)
            )
            self.card_data.at[index, "total_offers"] = offered
            self.card_data.at[index, "total_picks"] = picked
            self.card_data.at[index, "pickrate"] = picked / offered if offered else 0.0
            self.card_data.at[index, "winrate"] = wins / picked if picked else 0.0

        return self.carddatabase, self.rarity_sorted_list, self.card_data, self.patch_notes

    def _get_pair_counts(self, character, versions=None):
        if versions is None:
            cache_versions = None
        elif isinstance(versions, str):
            cache_versions = (versions,)
        else:
            cache_versions = tuple(versions)
        cache_key = (character, cache_versions)

        with self.cache_lock:
            if cache_key in self.pair_cache:
                return self.pair_cache[cache_key]

            if character == "colorless":
                pair_counts = None
                for store_character in self.store.characters:
                    counts = self.store.aggregate_arrays(
                        ["colorless_pair_counts"],
                        character=store_character,
                        versions=versions,
                    )["colorless_pair_counts"]
                    if pair_counts is None:
                        pair_counts = counts
                    else:
                        pair_counts += counts
                names = self.store.card_names(self.store.characters[0], "colorless")
            else:
                store_character = self.characters[character]
                pair_counts = self.store.aggregate_arrays(
                    ["colored_pair_counts"],
                    character=store_character,
                    versions=versions,
                )["colored_pair_counts"]
                names = self.store.card_names(store_character, "colored")

            indices = [
                i for i, name in enumerate(names) if (character, name) in self.known_cards
            ]
            self.pair_cache[cache_key] = (
                pair_counts, [names[i] for i in indices], indices
            )
            return self.pair_cache[cache_key]

    def get_comparison_data(
        self, character, picked_upgrade, not_picked_upgrade, versions=None
    ):
        pair_counts, names, indices = self._get_pair_counts(character, versions)
        picked_upgraded = picked_upgrade == "on"
        not_picked_upgraded = not_picked_upgrade == "on"
        selected = np.ix_(indices, indices)

        wins = pair_counts[int(picked_upgraded), int(not_picked_upgraded)][selected]
        losses = pair_counts[int(not_picked_upgraded), int(picked_upgraded)][
            selected
        ].T
        sample_size = wins + losses

        # Same-base-card comparisons cannot occur in a reward. Keep the
        # diagonal free for a different statistic in a future visualization.
        valid = (sample_size > 0) & ~np.eye(len(names), dtype=bool)
        picked_indices, rejected_indices = np.nonzero(valid)

        picked_suffix = "+1" if picked_upgraded else ""
        not_picked_suffix = "+1" if not_picked_upgraded else ""
        return pd.DataFrame({
            "picked": [names[i] + picked_suffix for i in picked_indices],
            "not_picked": [
                names[i] + not_picked_suffix for i in rejected_indices
            ],
            "count": wins[valid],
            "times_picked_then_offered": sample_size[valid],
            "pickrate": wins[valid] / sample_size[valid],
        })
     
    def get_comparison_per_patch(self, selected_character="THE_SILENT", build_versions="main"):
        """Return card pick and win rates for every stored build version."""
        selected_character = _character_name(selected_character)
        if selected_character == "colorless":
            store_characters = self.store.characters
            pool = "colorless"
        else:
            try:
                store_characters = [self.characters[selected_character]]
            except KeyError as error:
                raise ValueError(f"Unknown character: {selected_character}") from error
            pool = "colored"

        array_names = [
            f"{pool}_{stat}"
            for stat in ("offered", "picked", "picked_win")
        ]
        rows = []
        
        if build_versions == "main":
            versions = constants.main_versions
        elif build_versions == "beta":
            versions = constants.beta_versions
        else:
            versions = constants.build_versions

        cache_key = (selected_character, tuple(versions))
        with self.cache_lock:
            cached = self.patch_cache.get(cache_key)
        if cached is not None:
            return cached

        names = self.store.card_names(store_characters[0], pool)
        for version in self.store.versions:
            if version not in versions:
                continue

            counts = None
            for store_character in store_characters:
                character_counts = self.store.aggregate_arrays(
                    array_names,
                    character=store_character,
                    versions=[version],
                )
                if counts is None:
                    counts = character_counts
                else:
                    for name in array_names:
                        counts[name] += character_counts[name]

            statistics = {}
            for index, name in enumerate(names):
                for upgrade in (0, 1):
                    card_name = name + "+1" if upgrade else name
                    key = (selected_character, card_name)
                    if key not in self.known_cards:
                        continue

                    totals = statistics.setdefault(key, [0, 0, 0])
                    for offset, stat in enumerate(("offered", "picked", "picked_win")):
                        totals[offset] += int(
                            counts[f"{pool}_{stat}"][upgrade, index]
                        )

            selected_cards = self.metadata[
                self.metadata["color"] == selected_character
            ]
            for _, card in selected_cards.iterrows():
                offered, picked, wins = statistics.get(
                    (card["color"], card["name"]), (0, 0, 0)
                )
                rows.append(
                    {
                        "card": card["name"],
                        "patch": version,
                        "pickrate": 100 * picked / offered if offered else 0.0,
                        "winrate": 100 * wins / picked if picked else 0.0,
                    }
                )

        result = pd.DataFrame(rows)
        with self.cache_lock:
            self.patch_cache.setdefault(cache_key, result)
            return self.patch_cache[cache_key]

    

def create_data_provider(source, location=None):
    if source == "smalldataset":
        if location is not None:
            raise ValueError("smalldataset does not take --location")
        return SmallDatasetProvider()
    if source == "fulldataset":
        if location is None:
            raise ValueError("fulldataset requires --location")
        return FullDatasetProvider(location)
    if source == "remotedataset":
        if location is None:
            raise ValueError("remotedataset requires --location")
        raise NotImplementedError("remotedataset is not implemented yet")
    raise ValueError(f"Unknown data source: {source}")
