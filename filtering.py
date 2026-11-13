"""Filtering and ordering logic shared by visualizations."""

import pandas as pd


def filter_data(df, character, picked_upgrade, not_picked_upgrade):
    """Filter comparison counts according to both heatmap axis versions."""
    filtered = df.copy()

    if character == "all":
        return filtered

    picked_character = character + "+1" if picked_upgrade == "on" else character
    not_picked_character = character + "+1" if not_picked_upgrade == "on" else character
    return filtered[
        (filtered["picked_character"] == picked_character)
        & (filtered["not_picked_character"] == not_picked_character)
    ]


def get_card_order(
    filtered,
    not_picked_upgrade,
    order_by="pickrate",
    rarity_sorted_list=None,
):
    """Return x and y card orders for independently versioned heatmap axes."""
    cards = filtered["picked"].unique().tolist()

    if order_by == "a-z":
        card_order_x = sorted(cards)
    elif order_by == "rarity" and rarity_sorted_list is not None:
        card_order_x = [card for card in rarity_sorted_list if card in set(cards)]
    elif order_by == "pickrate":
        card_order_x = (
            filtered.groupby("picked", as_index=False)["pickrate"]
            .mean()
            .sort_values("pickrate", ascending=False)["picked"]
            .tolist()
        )
    else:
        card_order_x = sorted(cards)

    suffix = "+1" if not_picked_upgrade == "on" else ""
    card_order_y = [card.removesuffix("+1") + suffix for card in card_order_x]

    return card_order_x, card_order_y


def add_rarity_lines(heatmap, card_order_x, carddatabase):

    uncommon_breakpoint = 0
    common_breakpoint = 0
    for card_name in card_order_x:
        card_info = carddatabase[carddatabase["name"] == card_name]

        if not card_info.empty:
            rarity = card_info["rarity"].values[0]
            if rarity == "Uncommon":
                uncommon_breakpoint += 1
            elif rarity == "Common":
                common_breakpoint += 1

    uncommon_breakpoint = uncommon_breakpoint + common_breakpoint

    n = len(card_order_x)
    common_breakpoint_fraction = common_breakpoint / n
    uncommon_breakpoint_fraction = uncommon_breakpoint / n

    heatmap.add_shape(
        type="line",
        x0=common_breakpoint_fraction,
        x1=common_breakpoint_fraction,
        y0=0,
        y1=1,
        xref="paper",
        yref="paper",
        line=dict(color="green", width=2, dash="dash"),
    )

    heatmap.add_shape(
        type="line",
        x0=uncommon_breakpoint_fraction,
        x1=uncommon_breakpoint_fraction,
        y0=0,
        y1=1,
        xref="paper",
        yref="paper",
        line=dict(color="green", width=2, dash="dash"),
    )

    heatmap.add_shape(
        type="line",
        x0=0,
        x1=1,
        y0=1 - common_breakpoint_fraction,
        y1=1 - common_breakpoint_fraction,
        xref="paper",
        yref="paper",
        line=dict(color="green", width=2, dash="dash"),
    )

    heatmap.add_shape(
        type="line",
        x0=0,
        x1=1,
        y0=1 - uncommon_breakpoint_fraction,
        y1=1 - uncommon_breakpoint_fraction,
        xref="paper",
        yref="paper",
        line=dict(color="green", width=2, dash="dash"),
    )
