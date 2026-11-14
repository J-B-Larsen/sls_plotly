"""Filtering helpers for the legacy comparison dataset."""


def filter_data(df, character, picked_upgrade, not_picked_upgrade):
    """Filter comparison counts according to both heatmap axis versions."""
    if character == "all":
        return df.copy()

    picked_character = character + "+1" if picked_upgrade == "on" else character
    not_picked_character = character + "+1" if not_picked_upgrade == "on" else character
    return df[
        (df["picked_character"] == picked_character)
        & (df["not_picked_character"] == not_picked_character)
    ].copy()
