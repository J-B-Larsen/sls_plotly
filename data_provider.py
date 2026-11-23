"""Provide card statistics and comparisons from either data source."""

from pathlib import Path
from threading import Lock

import numpy as np
import pandas as pd

from sls_plotly.card_aggregate_store import CardAggregateStore
from sls_plotly.data import load_card_data, load_data, load_patch_notes
from sls_plotly.filtering import filter_data
import sls_plotly.constants as constants


_EXPLORER_STATS = ("offered", "picked", "picked_win")
_EXPLORER_POOLS = ("colored", "colorless")


def _character_name(name):
    """Convert names from the aggregate store to the UI's character names."""
    name = name.lower().replace("_", "").replace(" ", "")
    return "silent" if name == "thesilent" else name


def _patch_rates(data):
    offers = data["total_offers"]
    picks = data["total_picks"]
    data["pickrate"] = 100 * picks / offers.where(offers > 0)
    data["winrate"] = 100 * data["picked_wins"] / picks.where(picks > 0)
    return data


class DataProvider:
    """Return the same card tables regardless of where they are stored."""

    has_patch_context = True

    def get_card_data(self):
        raise NotImplementedError

    def get_card_explorer_data(
        self,
        *,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        raise NotImplementedError

    def get_card_context_grid(self, card, color, *, ascensions=None):
        raise NotImplementedError

    def get_comparison_data(
        self,
        character,
        picked_upgrade,
        not_picked_upgrade,
        versions=None,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        raise NotImplementedError

    def get_pair_context(
        self,
        character,
        picked_upgrade,
        not_picked_upgrade,
        picked_card,
        not_picked_card,
        dimension,
        versions=None,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        raise NotImplementedError

    def get_pair_version_history(
        self,
        character,
        picked_upgrade,
        not_picked_upgrade,
        picked_card,
        not_picked_card,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        raise NotImplementedError

    def get_context_config(self):
        raise NotImplementedError

    def get_comparison_per_patch(
        self, character, build_versions="main", ascension=None, floor=None
    ):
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
        self.patch_data = pd.read_csv(Path(__file__).with_name("patch_counts.csv.gz"))
        self.has_patch_context = {"ascension", "floor"}.issubset(self.patch_data.columns)

    def get_card_data(self):
        return self.carddatabase, self.rarity_sorted_list, self.card_data, self.patch_notes

    def get_card_explorer_data(
        self,
        *,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        return self.card_data

    def get_card_context_grid(self, card, color, *, ascensions=None):
        return pd.DataFrame()

    def get_comparison_data(
        self,
        character,
        picked_upgrade,
        not_picked_upgrade,
        versions=None,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        return filter_data(
            self.comparison_counts, character, picked_upgrade, not_picked_upgrade
        )

    def get_pair_context(
        self,
        character,
        picked_upgrade,
        not_picked_upgrade,
        picked_card,
        not_picked_card,
        dimension,
        versions=None,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        return pd.DataFrame()

    def get_pair_version_history(
        self,
        character,
        picked_upgrade,
        not_picked_upgrade,
        picked_card,
        not_picked_card,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        return pd.DataFrame()

    def get_context_config(self):
        return {
            "ascensions": [0, 20],
            "act_segments": [
                [1, 8], [9, 17], [18, 25], [26, 34],
                [35, 42], [43, 51], [52, None],
            ],
            "hp_bucket_size": 5,
            "hp_bucket_count": 20,
        }

    def get_comparison_per_patch(
        self, character="silent", build_versions="main", ascension=None, floor=None
    ):
        data = self.patch_data
        versions = constants.patches_for_group(build_versions)
        rows = data[
            (data["character"] == _character_name(character))
            & data["patch"].isin(versions)
        ]
        if not self.has_patch_context:
            if ascension is not None or floor is not None:
                raise ValueError("Run export_patch_counts.py to filter by Ascension or floor.")
            return _patch_rates(rows.copy())

        if ascension is not None:
            rows = rows[rows["ascension"] == ascension]
        if floor is not None:
            rows = rows[rows["floor"] == floor]
        counts = ["total_offers", "total_picks", "picked_wins"]
        totals = rows.groupby(
            ["character", "card", "patch"], as_index=False, sort=False
        )[counts].sum()
        return _patch_rates(totals)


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
        self.explorer_cache = {}
        self.cache_lock = Lock()
        self.card_data = None

    def get_card_data(self):
        if self.card_data is None:
            self.card_data = self.get_card_explorer_data()
        return self.carddatabase, self.rarity_sorted_list, self.card_data, self.patch_notes

    def _accumulate_explorer_pool(
        self,
        statistics,
        counts,
        *,
        store_character,
        pool,
        color,
    ):
        """Add one stored card pool's counters to explorer statistics."""
        names = self.store.card_names(store_character, pool)
        
        if pool == "colorless":
            # Only include cards that are actually curses/wounds in the explorer
            curse_like_cards = ["Wound", "Wound+1", "Burn", "Burn+1", "Dazed", "Dazed+1", "Slimed", "Slimed+1", "Void", "Void+1"]
            for name in names:
                if name not in curse_like_cards:
                    names.remove(name)
            
        
        for index, name in enumerate(names):
            for upgrade in (0, 1):
                card_name = name + "+1" if upgrade else name
                key = (color, card_name)
                if key not in self.known_cards:
                    continue

                totals = statistics.setdefault(key, [0, 0, 0])
                for offset, stat in enumerate(_EXPLORER_STATS):
                    totals[offset] += int(counts[f"{pool}_{stat}"][upgrade, index])

    def get_card_explorer_data(
        self,
        *,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        """Return card-level pick/win statistics for one explored context."""
        cache_key = (
            self._cache_selection(ascensions),
            self._cache_selection(act_segments),
            self._cache_selection(hp_buckets),
        )
        with self.cache_lock:
            cached = self.explorer_cache.get(cache_key)
        if cached is not None:
            return cached

        statistics = {}
        array_names = [
            f"{pool}_{stat}"
            for pool in _EXPLORER_POOLS
            for stat in _EXPLORER_STATS
        ]
        aggregate_args = {
            "ascensions": ascensions,
            "act_segments": act_segments,
            "hp_buckets": hp_buckets,
        }
        for store_character in self.store.characters:
            character = _character_name(store_character)
            counts = self.store.aggregate_arrays(
                array_names,
                character=store_character,
                **aggregate_args,
            )

            self._accumulate_explorer_pool(
                statistics,
                counts,
                store_character=store_character,
                pool="colored",
                color=character,
            )
            self._accumulate_explorer_pool(
                statistics,
                counts,
                store_character=store_character,
                pool="colorless",
                color="colorless",
            )

        result = self.metadata.copy()

        
        ## remove zero total_offers cards from the explorer data
        result = result[result.apply(lambda row: statistics.get((row["color"], row["name"]), [0, 0, 0])[0] > 0, axis=1)]
     
        
        
        for index, row in result.iterrows():
            offered, picked, wins = statistics.get(
                (row["color"], row["name"]), (0, 0, 0)
            )
            result.at[index, "total_offers"] = offered
            result.at[index, "total_picks"] = picked
            result.at[index, "pickrate"] = picked / offered if offered else 0.0
            result.at[index, "winrate"] = wins / picked if picked else 0.0

        with self.cache_lock:
            self.explorer_cache.setdefault(cache_key, result)
            return self.explorer_cache[cache_key]

    def get_card_context_grid(self, card, color, *, ascensions=None):
        """Return progression × HP pick-rate cells for one selected card."""
        if not card or color == "curse":
            return pd.DataFrame()

        pool = "colorless" if color == "colorless" else "colored"
        if pool == "colorless":
            store_characters = self.store.characters
        else:
            try:
                store_characters = [self.characters[color]]
            except KeyError:
                return pd.DataFrame()

        base_card = card.removesuffix("+1")
        upgraded = int(card.endswith("+1"))
        names = self.store.card_names(store_characters[0], pool)
        try:
            card_index = names.index(base_card)
        except ValueError:
            return pd.DataFrame()

        offered_name = f"{pool}_offered"
        picked_name = f"{pool}_picked"
        totals = None
        for store_character in store_characters:
            counts = self.store.aggregate_context_grid(
                [offered_name, picked_name],
                character=store_character,
                ascensions=ascensions,
            )
            if totals is None:
                totals = counts
            else:
                totals[offered_name] += counts[offered_name]
                totals[picked_name] += counts[picked_name]

        offered = totals[offered_name][:, :, upgraded, card_index]
        picked = totals[picked_name][:, :, upgraded, card_index]
        rows = []
        for segment, (first_floor, last_floor) in enumerate(self.store.act_segments):
            for bucket in range(self.store.hp_bucket_count):
                offers = int(offered[segment, bucket])
                picks = int(picked[segment, bucket])
                rows.append({
                    "segment": segment,
                    "first_floor": first_floor,
                    "last_floor": last_floor,
                    "bucket": bucket,
                    "first_hp": bucket * self.store.hp_bucket_size + 1,
                    "last_hp": (bucket + 1) * self.store.hp_bucket_size,
                    "offered": offers,
                    "picked": picks,
                    "pickrate": picks / offers if offers else np.nan,
                })
        return pd.DataFrame(rows)

    @staticmethod
    def _cache_selection(selection):
        """Return a hashable representation of one aggregate selection."""
        if selection is None:
            return None
        if isinstance(selection, (str, int)):
            return (selection,)
        return tuple(selection)

    def _get_pair_counts(
        self,
        character,
        versions=None,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        cache_key = (
            character,
            self._cache_selection(versions),
            self._cache_selection(ascensions),
            self._cache_selection(act_segments),
            self._cache_selection(hp_buckets),
        )

        with self.cache_lock:
            if cache_key in self.pair_cache:
                return self.pair_cache[cache_key]

            aggregate_args = {
                "versions": versions,
                "ascensions": ascensions,
                "act_segments": act_segments,
                "hp_buckets": hp_buckets,
            }
            if character == "colorless":
                pair_counts = None
                for store_character in self.store.characters:
                    counts = self.store.aggregate_arrays(
                        ["colorless_pair_counts"],
                        character=store_character,
                        **aggregate_args,
                    )["colorless_pair_counts"]
                    pair_counts = counts if pair_counts is None else pair_counts + counts
                names = self.store.card_names(self.store.characters[0], "colorless")
            else:
                store_character = self.characters[character]
                pair_counts = self.store.aggregate_arrays(
                    ["colored_pair_counts"],
                    character=store_character,
                    **aggregate_args,
                )["colored_pair_counts"]
                names = self.store.card_names(store_character, "colored")

            indices = [
                i for i, name in enumerate(names) if (character, name) in self.known_cards
            ]
            result = pair_counts, [names[i] for i in indices], indices
            self.pair_cache[cache_key] = result
            return result

    def get_comparison_data(
        self,
        character,
        picked_upgrade,
        not_picked_upgrade,
        versions=None,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        pair_counts, names, indices = self._get_pair_counts(
            character,
            versions=versions,
            ascensions=ascensions,
            act_segments=act_segments,
            hp_buckets=hp_buckets,
        )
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

    def _pair_preference(
        self,
        character,
        picked_upgrade,
        not_picked_upgrade,
        picked_card,
        not_picked_card,
        **aggregate_args,
    ):
        """Return preference and sample size for one card pair in one context."""
        pair_counts, names, indices = self._get_pair_counts(
            character, **aggregate_args
        )
        store_indices = dict(zip(names, indices))
        picked_name = picked_card.removesuffix("+1")
        not_picked_name = not_picked_card.removesuffix("+1")
        if picked_name not in store_indices or not_picked_name not in store_indices:
            return np.nan, 0

        picked_index = store_indices[picked_name]
        not_picked_index = store_indices[not_picked_name]
        picked_upgraded = int(picked_upgrade == "on")
        not_picked_upgraded = int(not_picked_upgrade == "on")

        picked_count = int(
            pair_counts[
                picked_upgraded,
                not_picked_upgraded,
                picked_index,
                not_picked_index,
            ]
        )
        not_picked_count = int(
            pair_counts[
                not_picked_upgraded,
                picked_upgraded,
                not_picked_index,
                picked_index,
            ]
        )
        sample_size = picked_count + not_picked_count
        preference = picked_count / sample_size if sample_size else np.nan
        return preference, sample_size

    def _pair_context_slices(self, dimension):
        """Describe the stored slices used by one pair-context view."""
        if dimension == "progression":
            return [
                (
                    {
                        "segment": index,
                        "first_floor": first_floor,
                        "last_floor": last_floor,
                    },
                    {"act_segments": [index]},
                )
                for index, (first_floor, last_floor)
                in enumerate(self.store.act_segments)
            ]
        if dimension == "hp":
            size = self.store.hp_bucket_size
            return [
                (
                    {
                        "bucket": index,
                        "first_hp": index * size + 1,
                        "last_hp": (index + 1) * size,
                    },
                    {"hp_buckets": [index]},
                )
                for index in range(self.store.hp_bucket_count)
            ]
        if dimension == "ascension":
            return [
                ({"ascension": ascension}, {"ascensions": [ascension]})
                for ascension in self.store.ascensions
            ]
        raise ValueError(f"Unknown pair-context dimension: {dimension}")

    def get_pair_context(
        self,
        character,
        picked_upgrade,
        not_picked_upgrade,
        picked_card,
        not_picked_card,
        dimension,
        versions=None,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        """Return one selected pair's preference across a stored context dimension."""
        rows = []
        base_filters = {
            "ascensions": ascensions,
            "act_segments": act_segments,
            "hp_buckets": hp_buckets,
        }
        for metadata, context_filter in self._pair_context_slices(dimension):
            aggregate_filters = {**base_filters, **context_filter}
            preference, sample_size = self._pair_preference(
                character,
                picked_upgrade,
                not_picked_upgrade,
                picked_card,
                not_picked_card,
                versions=versions,
                **aggregate_filters,
            )
            rows.append({
                **metadata,
                "pickrate": preference,
                "sample_size": sample_size,
            })
        return pd.DataFrame(rows)

    def get_pair_version_history(
        self,
        character,
        picked_upgrade,
        not_picked_upgrade,
        picked_card,
        not_picked_card,
        ascensions=None,
        act_segments=None,
        hp_buckets=None,
    ):
        """Return one selected pair's preference at each stored main version."""
        rows = []
        available_versions = set(self.store.versions)
        for version in constants.main_versions:
            if version not in available_versions:
                continue
            preference, sample_size = self._pair_preference(
                character,
                picked_upgrade,
                not_picked_upgrade,
                picked_card,
                not_picked_card,
                versions=[version],
                ascensions=ascensions,
                act_segments=act_segments,
                hp_buckets=hp_buckets,
            )
            rows.append({
                "version": version,
                "pickrate": preference,
                "sample_size": sample_size,
            })
        return pd.DataFrame(rows)

    def get_context_config(self):
        """Return the context dimensions encoded by the aggregate store."""
        return {
            "ascensions": self.store.ascensions,
            "act_segments": self.store.act_segments,
            "hp_bucket_size": self.store.hp_bucket_size,
            "hp_bucket_count": self.store.hp_bucket_count,
        }

    def get_comparison_per_patch(
        self, selected_character="THE_SILENT", build_versions="main", ascension=None, floor=None
    ):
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
        
        versions = constants.patches_for_group(build_versions)

        cache_key = (selected_character, tuple(versions), ascension, floor)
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
                    ascensions=ascension,
                    act_segments=floor,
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
                        "total_offers": offered,
                        "total_picks": picked,
                        "picked_wins": wins,
                    }
                )

        result = _patch_rates(pd.DataFrame.from_records(
            rows, columns=["card", "patch", "total_offers", "total_picks", "picked_wins"]
        ))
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
