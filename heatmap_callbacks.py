"""Dash callbacks for the card-comparison heatmap tab."""

from dash import Input, Output, State
import plotly.graph_objects as go

from sls_plotly.comparison import build_version_difference, get_card_order
from sls_plotly.heatmap import SELECTABLE_TRACE_INDEX, add_rarity_lines, create_heatmap
from sls_plotly.opponent_profile import create_opponent_profile_figure
from sls_plotly.pair_history import create_pair_version_history_figure
from sls_plotly.pair_context import (
    create_pair_context_difference_figure,
    create_pair_context_figure,
)


_CONTEXT_DIMENSIONS = {"ascensions", "act_segments", "hp_buckets"}


def _provider_version(value):
    """Translate the UI's All versions value to the provider convention."""
    return None if value == "all" else value


def _version_label(value):
    """Return the version label shown in heatmap hover text."""
    return "All versions" if value == "all" else value


def _context_args(filters, *, exclude=None):
    """Return provider selection arguments from the shared context filters."""
    filters = filters or {}
    return {
        name: values
        for name, values in filters.items()
        if name in _CONTEXT_DIMENSIONS and name != exclude and values
    }


def _selected_heatmap_cell(click_data):
    """Return a clicked data cell, excluding no-data and diagonal traces."""
    if not click_data or not click_data.get("points"):
        return None

    point = click_data["points"][0]
    return point if point.get("curveNumber") == SELECTABLE_TRACE_INDEX else None


def _selected_pair(click_data, order):
    """Return the selected pair when it is valid for the current heatmap."""
    if not order:
        return None

    selected_cell = _selected_heatmap_cell(click_data)
    if not selected_cell:
        return None

    picked_card = selected_cell["x"]
    not_picked_card = selected_cell["y"]
    if picked_card not in order["x"] or not_picked_card not in order["y"]:
        return None
    return picked_card, not_picked_card


def _comparison_data(
    provider,
    order,
    mode,
    preference_version,
    from_version,
    to_version,
    context_filters,
):
    """Load the pairwise data represented by the current heatmap view."""
    comparison_args = (
        order["character"],
        order["picked_upgrade"],
        order["not_picked_upgrade"],
    )
    context_args = _context_args(context_filters)

    if mode == "difference":
        from_data = provider.get_comparison_data(
            *comparison_args,
            versions=_provider_version(from_version),
            **context_args,
        )
        to_data = provider.get_comparison_data(
            *comparison_args,
            versions=_provider_version(to_version),
            **context_args,
        )
        return build_version_difference(from_data, to_data)

    return provider.get_comparison_data(
        *comparison_args,
        versions=_provider_version(preference_version),
        **context_args,
    )


def register_heatmap_callbacks(
    app,
    provider,
    card_database,
    rarity_order,
):
    """Register callbacks belonging to the card-comparison heatmap tab."""

    @app.callback(
        Output("preference-version-control", "style"),
        Output("version-comparison-controls", "style"),
        Output("comparison-heatmap", "clickData"),
        Input("heatmap-view-mode", "value"),
    )
    def toggle_version_controls(mode):
        if mode == "difference":
            return {"display": "none"}, {"display": "flex"}, None
        return {}, {"display": "none"}, None

    @app.callback(
        Output("heatmap-context-filters", "data"),
        Input("context-ascension", "value"),
        Input("context-progression", "value"),
        Input("context-hp", "value"),
        State("context-progression", "max"),
        State("context-hp", "max"),
    )
    def update_context_filters(
        ascension, progression_range, hp_range, max_progression, max_hp
    ):
        """Normalize the visible context controls into provider selections."""
        filters = {}
        if ascension != "all":
            filters["ascensions"] = [int(ascension)]

        if progression_range and progression_range != [0, max_progression]:
            first, last = map(int, progression_range)
            filters["act_segments"] = list(range(first, last + 1))

        if hp_range and hp_range != [0, max_hp]:
            first, last = map(int, hp_range)
            filters["hp_buckets"] = list(range(first, last + 1))

        return filters

    @app.callback(
        Output("context-ascension", "value"),
        Output("context-progression", "value"),
        Output("context-hp", "value"),
        Input("context-reset", "n_clicks"),
        State("context-progression", "max"),
        State("context-hp", "max"),
        prevent_initial_call=True,
    )
    def reset_context_filters(_clicks, max_progression, max_hp):
        """Reset all shared context filters to their full ranges."""
        return "all", [0, max_progression], [0, max_hp]

    @app.callback(
        Output("card-order-store", "data"),
        Input("character-dropdown1", "value"),
        Input("picked-upgrade-radio", "value"),
        Input("not-picked-upgrade-radio", "value"),
        Input("Sort_order", "value"),
        Input("heatmap-view-mode", "value"),
        Input("heatmap-preference-version", "value"),
        Input("heatmap-context-filters", "data"),
    )
    def update_card_order(
        character,
        picked_upgrade,
        not_picked_upgrade,
        sort_order,
        mode,
        preference_version,
        context_filters,
    ):
        """Recalculate card order when an ordering input changes."""
        version = (
            _provider_version(preference_version) if mode == "preference" else None
        )
        data = provider.get_comparison_data(
            character,
            picked_upgrade,
            not_picked_upgrade,
            versions=version,
            **_context_args(context_filters),
        )
        x_order, y_order = get_card_order(
            data,
            not_picked_upgrade,
            sort_order,
            rarity_order,
        )
        return {
            "character": character,
            "picked_upgrade": picked_upgrade,
            "not_picked_upgrade": not_picked_upgrade,
            "sort_order": sort_order,
            "x": x_order,
            "y": y_order,
        }

    @app.callback(
        Output("comparison-heatmap", "figure"),
        Input("card-order-store", "data"),
        Input("comparison-heatmap", "clickData"),
        Input("heatmap-view-mode", "value"),
        Input("heatmap-preference-version", "value"),
        Input("heatmap-version-from", "value"),
        Input("heatmap-version-to", "value"),
        Input("heatmap-context-filters", "data"),
    )
    def update_heatmap(
        order,
        click_data,
        mode,
        preference_version,
        from_version,
        to_version,
        context_filters,
    ):
        """Render the heatmap for the selected comparison state."""
        if not order:
            return go.Figure()

        data = _comparison_data(
            provider,
            order,
            mode,
            preference_version,
            from_version,
            to_version,
            context_filters,
        )
        if data.empty and mode != "difference":
            return go.Figure()

        selected_cell = _selected_heatmap_cell(click_data)
        figure = create_heatmap(
            data,
            order["x"],
            order["y"],
            selected_cell,
            mode=mode,
            from_version=_version_label(from_version),
            to_version=_version_label(to_version),
        )

        if order["sort_order"] == "rarity":
            add_rarity_lines(figure, order["x"], card_database)
        return figure

    @app.callback(
        Output("pair-context", "figure"),
        Input("comparison-heatmap", "clickData"),
        Input("heatmap-view-mode", "value"),
        Input("card-order-store", "data"),
        Input("heatmap-preference-version", "value"),
        Input("heatmap-version-from", "value"),
        Input("heatmap-version-to", "value"),
        Input("pair-context-dimension", "value"),
        Input("heatmap-context-filters", "data"),
    )
    def update_pair_context(
        click_data,
        mode,
        order,
        preference_version,
        from_version,
        to_version,
        dimension,
        context_filters,
    ):
        """Show the selected pair across one stored context dimension."""
        selected_pair = _selected_pair(click_data, order)
        if not selected_pair:
            return go.Figure()

        dimension_filter = {
            "progression": "act_segments",
            "hp": "hp_buckets",
            "ascension": "ascensions",
        }[dimension]
        picked_card, not_picked_card = selected_pair
        pair_args = (
            order["character"],
            order["picked_upgrade"],
            order["not_picked_upgrade"],
            picked_card,
            not_picked_card,
            dimension,
        )
        context_args = _context_args(context_filters, exclude=dimension_filter)

        if mode == "difference":
            from_context = provider.get_pair_context(
                *pair_args,
                versions=_provider_version(from_version),
                **context_args,
            )
            to_context = provider.get_pair_context(
                *pair_args,
                versions=_provider_version(to_version),
                **context_args,
            )
            return create_pair_context_difference_figure(
                from_context,
                to_context,
                dimension,
                picked_card,
                not_picked_card,
                _version_label(from_version),
                _version_label(to_version),
            )

        context = provider.get_pair_context(
            *pair_args,
            versions=_provider_version(preference_version),
            **context_args,
        )
        return create_pair_context_figure(
            context, dimension, picked_card, not_picked_card
        )

    @app.callback(
        Output("pair-version-history", "figure"),
        Input("comparison-heatmap", "clickData"),
        Input("heatmap-view-mode", "value"),
        Input("card-order-store", "data"),
        Input("heatmap-preference-version", "value"),
        Input("heatmap-version-from", "value"),
        Input("heatmap-version-to", "value"),
        Input("heatmap-context-filters", "data"),
    )
    def update_pair_version_history(
        click_data,
        mode,
        order,
        preference_version,
        from_version,
        to_version,
        context_filters,
    ):
        """Show the selected pair's preference across main game versions."""
        selected_pair = _selected_pair(click_data, order)
        if not selected_pair:
            return go.Figure()

        picked_card, not_picked_card = selected_pair
        history = provider.get_pair_version_history(
            order["character"],
            order["picked_upgrade"],
            order["not_picked_upgrade"],
            picked_card,
            not_picked_card,
            **_context_args(context_filters),
        )
        return create_pair_version_history_figure(
            history,
            picked_card,
            not_picked_card,
            selected_version=(
                preference_version if mode == "preference" else None
            ),
            from_version=from_version if mode == "difference" else None,
            to_version=to_version if mode == "difference" else None,
        )

    @app.callback(
        Output("opponent-profile", "figure"),
        Input("comparison-heatmap", "clickData"),
        Input("heatmap-view-mode", "value"),
        Input("card-order-store", "data"),
        Input("heatmap-preference-version", "value"),
        Input("heatmap-version-from", "value"),
        Input("heatmap-version-to", "value"),
        Input("heatmap-context-filters", "data"),
    )
    def update_opponent_profile(
        click_data,
        mode,
        order,
        preference_version,
        from_version,
        to_version,
        context_filters,
    ):
        """Show the clicked picked card against all sufficiently observed alternatives."""
        selected_pair = _selected_pair(click_data, order)
        if not selected_pair:
            return go.Figure()

        data = _comparison_data(
            provider,
            order,
            mode,
            preference_version,
            from_version,
            to_version,
            context_filters,
        )
        return create_opponent_profile_figure(
            data,
            selected_pair[0],
            mode=mode,
            from_version=_version_label(from_version),
            to_version=_version_label(to_version),
        )
