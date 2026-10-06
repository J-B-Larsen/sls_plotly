"""Filtering and ordering logic shared by visualizations."""

import pandas as pd


def filter_data(df, characterX, vs_upgrade):
    """Filter comparison counts according to the current UI selections."""
    filtered = df.copy()

    if characterX != "all":
        filtered = filtered[filtered["picked_character"] == characterX]

    characterY = characterX + "+1" if vs_upgrade == "on" else characterX
    if characterY != "all":
        filtered = filtered[filtered["not_picked_character"] == characterY]

    return filtered


def get_card_order(
    filtered,
    vs_upgrade,
    order_by="pickrate",
    rarity_sorted_list=None,
):
    """Return x and y card orders for a heatmap."""
    cards = filtered["picked"].unique().tolist()
    other_cards = filtered["not_picked"].unique().tolist()

    if order_by == "a-z":
        card_order_x = sorted(cards)
        card_order_y = sorted(other_cards) if vs_upgrade == "on" else card_order_x
    elif order_by == "rarity" and rarity_sorted_list is not None:
        card_order_x = [card for card in rarity_sorted_list if card in set(cards)]
        card_order_y = (
            [card + "+1" for card in card_order_x]
            if vs_upgrade == "on"
            else card_order_x
        )
    elif order_by == "pickrate":
        card_order_x = (
            filtered.groupby("picked", as_index=False)["pickrate"]
            .mean()
            .sort_values("pickrate", ascending=False)["picked"]
            .tolist()
        )
        card_order_y = (
            [card + "+1" for card in card_order_x]
            if vs_upgrade == "on"
            else card_order_x
        )
    else:
        card_order_x = sorted(cards)
        card_order_y = sorted(other_cards) if vs_upgrade == "on" else card_order_x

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
