"""Dash callbacks for the card-comparison heatmap tab."""

from dash import Input, Output
import plotly.graph_objects as go

from sls_plotly.Parallel import parallel
from sls_plotly.comparison import build_version_difference, get_card_order
from sls_plotly.heatmap import SELECTABLE_TRACE_INDEX, add_rarity_lines, create_heatmap


def _provider_version(value):
    """Translate the UI's All versions value to the provider convention."""
    return None if value == "all" else value


def _version_label(value):
    """Return the version label shown in heatmap hover text."""
    return "All versions" if value == "all" else value


def _selected_preference_cell(click_data):
    """Return a clicked data cell, excluding no-data and diagonal traces."""
    if not click_data or not click_data.get("points"):
        return None

    point = click_data["points"][0]
    return point if point.get("curveNumber") == SELECTABLE_TRACE_INDEX else None


def _comparison_data(provider, order, mode, preference_version, from_version, to_version):
    """Load the pairwise data represented by the current heatmap view."""
    comparison_args = (
        order["character"],
        order["picked_upgrade"],
        order["not_picked_upgrade"],
    )

    if mode == "difference":
        from_data = provider.get_comparison_data(
            *comparison_args, versions=_provider_version(from_version)
        )
        to_data = provider.get_comparison_data(
            *comparison_args, versions=_provider_version(to_version)
        )
        return build_version_difference(from_data, to_data)

    return provider.get_comparison_data(
        *comparison_args, versions=_provider_version(preference_version)
    )


def register_heatmap_callbacks(
    app,
    provider,
    card_database,
    rarity_order,
    card_data,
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
        Output("card-order-store", "data"),
        Input("character-dropdown1", "value"),
        Input("picked-upgrade-radio", "value"),
        Input("not-picked-upgrade-radio", "value"),
        Input("Sort_order", "value"),
        Input("heatmap-view-mode", "value"),
        Input("heatmap-preference-version", "value"),
    )
    def update_card_order(
        character,
        picked_upgrade,
        not_picked_upgrade,
        sort_order,
        mode,
        preference_version,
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
    )
    def update_heatmap(
        order,
        click_data,
        mode,
        preference_version,
        from_version,
        to_version,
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
        )
        if data.empty and mode != "difference":
            return go.Figure()

        selected_cell = (
            _selected_preference_cell(click_data) if mode == "preference" else None
        )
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
        Output("parallel-categories", "figure"),
        Input("comparison-heatmap", "clickData"),
        Input("heatmap-view-mode", "value"),
    )
    def update_parallel_categories(click_data, mode):
        """Render the current RHS view for a selected preference cell."""
        selected_cell = (
            _selected_preference_cell(click_data) if mode == "preference" else None
        )
        return parallel(card_data, selected_cell) if selected_cell else go.Figure()
