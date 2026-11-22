"""Dash callbacks for the card-data explorer tab."""

from dash import Input, Output, ctx, no_update

from sls_plotly.winrate import (
    card_context_heatmap,
    pickrate_horizon,
    winrate,
    winrate_horizon,
)


def _ascension_filter(value):
    """Translate the UI's ascension value into a provider selection."""
    return None if value == "all" else [int(value)]


def _context_filters(context_selection):
    """Extract progression and HP filters from the context store."""
    selection = context_selection or {}
    return selection.get("act_segments"), selection.get("hp_buckets")


def _explorer_data(provider, ascension, context_selection):
    """Load card-explorer statistics for the current UI filters."""
    act_segments, hp_buckets = _context_filters(context_selection)
    return provider.get_card_explorer_data(
        ascensions=_ascension_filter(ascension),
        act_segments=act_segments,
        hp_buckets=hp_buckets,
    )


def _context_label(context_selection, hp_bucket_size):
    """Describe the progression/HP region currently filtering the scatter."""
    act_segments, hp_buckets = _context_filters(context_selection)
    if not act_segments or not hp_buckets:
        return "Scatter uses all progression and HP buckets."

    first_hp = min(hp_buckets) * hp_bucket_size + 1
    last_hp = (max(hp_buckets) + 1) * hp_bucket_size
    return (
        f"Scatter context: {len(act_segments)} progression segment(s), "
        f"HP {first_hp}–{last_hp}."
    )


def _selected_card_names(selection):
    """Extract card names from Plotly scatter selection data."""
    names = []
    for point in (selection or {}).get("points", []):
        customdata = point.get("customdata")
        if not isinstance(customdata, (list, tuple)) or len(customdata) < 3:
            continue
        if isinstance(customdata[2], str):
            names.append(customdata[2])
    return names


def _selected_context_cells(selection):
    """Extract (progression segment, HP bucket) pairs from a heatmap brush."""
    cells = []
    for point in (selection or {}).get("points", []):
        customdata = point.get("customdata")
        if not isinstance(customdata, (list, tuple)) or len(customdata) != 2:
            continue
        cells.append((int(customdata[0]), int(customdata[1])))
    return cells


def _clicked_card_name(click_data):
    """Return the card name carried by a clicked scatter point, if present."""
    points = (click_data or {}).get("points", [])
    if not points:
        return None

    customdata = points[0].get("customdata")
    if not isinstance(customdata, (list, tuple)) or len(customdata) < 3:
        return None

    name = customdata[2]
    return name if isinstance(name, str) else None


def _card_color(card_data, card):
    """Look up the data color/pool for one card name."""
    if not card:
        return None
    match = card_data.loc[card_data["name"].eq(card)]
    return None if match.empty else match.iloc[0]["color"]


def register_card_explorer_callbacks(app, provider, card_data):
    """Register callbacks belonging to the card-data explorer tab."""
    hp_bucket_size = provider.get_context_config()["hp_bucket_size"]

    @app.callback(
        Output("pick/winrate", "figure"),
        Output("explorer-context-label", "children"),
        Input("character-dropdown1", "value"),
        Input("card-select-explorer", "value"),
        Input("explorer-ascension", "value"),
        Input("explorer-context-store", "data"),
    )
    def update_pick_winrate(character, selected_card, ascension, context_selection):
        data = _explorer_data(provider, ascension, context_selection)
        label = _context_label(context_selection, hp_bucket_size)
        return winrate(data, character, selected_card), label

    @app.callback(
        Output("pickrate-horizon", "figure"),
        Output("winrate-horizon", "figure"),
        Input("pick/winrate", "selectedData"),
        Input("explorer-ascension", "value"),
        Input("explorer-context-store", "data"),
    )
    def update_horizons(selection, ascension, context_selection):
        data = _explorer_data(provider, ascension, context_selection)

        # A filter change rebuilds the scatter, so only a direct scatter event
        # should carry its selected cards into the marginals.
        selected_cards = (
            _selected_card_names(selection)
            if ctx.triggered_id == "pick/winrate"
            else None
        )
        return (
            pickrate_horizon(data, selected_cards),
            winrate_horizon(data, selected_cards),
        )

    @app.callback(
        Output("card-context-heatmap", "figure"),
        Input("card-select-explorer", "value"),
        Input("explorer-ascension", "value"),
        Input("explorer-context-store", "data"),
    )
    def update_card_context(selected_card, ascension, context_selection):
        color = _card_color(card_data, selected_card)
        card = selected_card if color is not None else None
        context = provider.get_card_context_grid(
            card,
            color,
            ascensions=_ascension_filter(ascension),
        )
        return card_context_heatmap(context, card, context_selection)

    @app.callback(
        Output("explorer-context-store", "data"),
        Input("card-context-heatmap", "selectedData"),
        Input("explorer-context-reset", "n_clicks"),
        prevent_initial_call=True,
    )
    def update_explorer_context(selection, _reset_clicks):
        if ctx.triggered_id == "explorer-context-reset":
            return None

        cells = _selected_context_cells(selection)
        if not cells:
            return no_update

        return {
            "act_segments": sorted({segment for segment, _bucket in cells}),
            "hp_buckets": sorted({bucket for _segment, bucket in cells}),
        }

    @app.callback(
        Output("card-select-explorer", "value"),
        Input("pick/winrate", "clickData"),
        prevent_initial_call=True,
    )
    def select_clicked_card(click_data):
        return _clicked_card_name(click_data) or no_update
