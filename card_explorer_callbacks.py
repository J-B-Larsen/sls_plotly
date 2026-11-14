"""Dash callbacks for the card-data explorer tab."""

from dash import Input, Output

from sls_plotly.winrate import winrate


def register_card_explorer_callbacks(app, card_data):
    """Register callbacks belonging to the card-data explorer tab."""

    @app.callback(
        Output("pick/winrate", "figure"),
        Input("character-dropdown1", "value"),
        Input("card-select-explorer", "value"),
    )
    def update_pick_winrate(character, selected_card):
        return winrate(card_data, character, selected_card)
