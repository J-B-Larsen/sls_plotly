"""Card-comparison ordering and derived metrics."""

PAIR_COLUMNS = ["picked", "not_picked"]
MIN_OBSERVATIONS = 50


def get_card_order(
    comparison_data,
    not_picked_upgrade,
    order_by="pickrate",
    rarity_sorted_list=None,
):
    """Return x and y card orders for independently versioned heatmap axes."""
    cards = comparison_data["picked"].unique().tolist()

    if order_by == "a-z":
        card_order_x = sorted(cards)
    elif order_by == "rarity" and rarity_sorted_list is not None:
        card_set = set(cards)
        card_order_x = [card for card in rarity_sorted_list if card in card_set]
    elif order_by == "pickrate":
        card_order_x = (
            comparison_data.groupby("picked", as_index=False)["pickrate"]
            .mean()
            .sort_values("pickrate", ascending=False)["picked"]
            .tolist()
        )
    else:
        card_order_x = sorted(cards)

    suffix = "+1" if not_picked_upgrade == "on" else ""
    card_order_y = [card.removesuffix("+1") + suffix for card in card_order_x]
    return card_order_x, card_order_y


def build_version_difference(from_data, to_data):
    """Build pairwise preference changes between two version selections."""
    measure_columns = PAIR_COLUMNS + ["pickrate", "times_picked_then_offered"]
    difference = from_data[measure_columns].merge(
        to_data[measure_columns],
        on=PAIR_COLUMNS,
        how="outer",
        suffixes=("_from", "_to"),
    ).rename(
        columns={
            "pickrate_from": "from_pickrate",
            "pickrate_to": "to_pickrate",
            "times_picked_then_offered_from": "from_sample_size",
            "times_picked_then_offered_to": "to_sample_size",
        }
    )

    sample_columns = ["from_sample_size", "to_sample_size"]
    difference[sample_columns] = difference[sample_columns].fillna(0)
    difference["times_picked_then_offered"] = difference[sample_columns].min(axis=1)
    difference["pickrate"] = (
        difference["to_pickrate"] - difference["from_pickrate"]
    ) * 100
    return difference
