"""Dash callbacks for the balance-over-time tab."""

from dash import Input, Output, State

from sls_plotly import constants
from sls_plotly.Connected_scatterplot import create_connected_scatterplot
from sls_plotly.layout import EMPTY_PATCH_NOTES, patch_slider_marks


def _card_pool_name(character):
    """Map the UI's card-pool name to card metadata naming."""
    color = character.lower()
    return "silent" if color == "the_silent" else color


def _cards_for_pool(card_data, character):
    """Return card names belonging to one selected card pool."""
    color = _card_pool_name(character)
    return card_data.loc[card_data["color"] == color, "name"].drop_duplicates().tolist()


def _patches_for_group(group):
    """Return build versions represented by a patch-group selection."""
    if group == "main":
        return constants.main_versions
    if group == "beta":
        return constants.beta_versions
    return constants.build_versions


def _format_patch_notes(patch_notes, card):
    """Format all known patch notes for one card as Markdown."""
    if card is None:
        return EMPTY_PATCH_NOTES

    changes = patch_notes.loc[patch_notes["name"] == card, "changes"]
    if changes.empty:
        return f"## Patch notes for {card}\n\nNo patch notes available for this card."

    lines = [f"## Patch notes for {card}", ""]
    for change in changes:
        lines.extend(
            [
                f"### Patch {change['patch']}",
                f"Release Date: {change['release_date']}",
                "",
                *[f"- {line}" for line in change["lines"]],
                "",
            ]
        )
    return "\n".join(lines).rstrip()


def register_balance_callbacks(app, provider, card_data, patch_notes):
    """Register callbacks belonging to the balance-over-time tab."""

    @app.callback(
        Output("card-select-over-time", "options"),
        Output("card-select-over-time", "value"),
        Input("character-dropdown_connected_scatterplot", "value"),
        State("card-select-over-time", "value"),
    )
    def update_card_options(character, selected_card):
        cards = _cards_for_pool(card_data, character)
        options = [{"label": card, "value": card} for card in cards]
        return options, selected_card if selected_card in cards else None

    @app.callback(
        Output("connected_scatterplot", "figure"),
        Input("patch-range", "value"),
        Input("card-select-over-time", "value"),
        Input("character-dropdown_connected_scatterplot", "value"),
        Input("patch-data-dropdown", "value"),
    )
    def update_connected_scatterplot(patch_range, selected_card, character, patch_group):
        data = provider.get_comparison_per_patch(
            character,
            build_versions=patch_group,
        )
        return create_connected_scatterplot(
            data,
            patch_range=patch_range,
            card_select=selected_card,
            build_versions=patch_group,
        )

    @app.callback(
        Output("patch-range", "marks"),
        Output("patch-range", "value"),
        Output("patch-range", "max"),
        Input("patch-data-dropdown", "value"),
    )
    def update_patch_slider(patch_group):
        patches = _patches_for_group(patch_group)
        max_patch = len(patches) - 1
        return patch_slider_marks(patches), [max_patch, max_patch], max_patch

    @app.callback(
        Output("patch-notes-card", "children"),
        Input("card-select-over-time", "value"),
    )
    def update_patch_notes(selected_card):
        return _format_patch_notes(patch_notes, selected_card)
