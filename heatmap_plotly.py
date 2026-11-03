"""Dash entry point for card comparison visualizations."""

import argparse
import sys
from pathlib import Path

from dash import Dash, Input, Output, Patch, State, no_update
import plotly.graph_objects as go

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sls_plotly import heatmap
from sls_plotly.data_provider import create_data_provider
from sls_plotly.filtering import add_rarity_lines, get_card_order
from sls_plotly.heatmap import create_heatmap
from sls_plotly.layout import create_layout
from sls_plotly.time_series import timeseries
from sls_plotly.winrate import winrate
from sls_plotly.Sankey import sankey



def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--datasource",
        choices=["smalldataset", "fulldataset", "remotedataset"],
        default="smalldataset",
    )
    parser.add_argument("--location")
    args = parser.parse_args()
    if args.datasource == "smalldataset" and args.location is not None:
        parser.error("--location is not used with smalldataset")
    if args.datasource != "smalldataset" and not args.location:
        parser.error("--location is required for this datasource")
    return args


if __name__ == "__main__":
    args = parse_args()
    provider = create_data_provider(args.datasource, args.location)
else:
    provider = create_data_provider("smalldataset")

carddatabase, rarity_sorted_list, card_data = provider.get_card_data()



card_data["color"] =card_data["color"].str.replace("+1", "", regex=False)

app = Dash(__name__)
app.layout = create_layout(card_data)

@app.callback(
    Output("card-order-store", "data"),
    Input("character-dropdown1", "value"),
    Input("vs-upgrade-radio", "value"),
    Input("Sort_order", "value"),
)
def update_card_order(character1, vs_upgrade, sort_order):
    """Calculate card ordering only when an ordering input changes."""
    filtered = provider.get_comparison_data(character1, vs_upgrade)
    if filtered.empty:
        return {
            "character": character1,
            "vs_upgrade": vs_upgrade,
            "sort_order": sort_order,
            "x": [],
            "y": [],
        }

    card_order_x, card_order_y = get_card_order(
        filtered,
        vs_upgrade,
        sort_order,
        rarity_sorted_list,
    )

    return {
        "character": character1,
        "vs_upgrade": vs_upgrade,
        "sort_order": sort_order,
        "x": card_order_x,
        "y": card_order_y,
    }


@app.callback(
    Output("comparison-heatmap", "figure"),
    Input("card-order-store", "data"),
    Input("comparison-heatmap", "clickData"),
    State("character-dropdown1", "value"),
    State("vs-upgrade-radio", "value"),
    State("comparison-heatmap", "hoverData"),
)
def update_heatmap(order_data, clickData, character1, vs_upgrade, hoverData):
    """Update the heatmap using the cached card order."""
    filtered = provider.get_comparison_data(character1, vs_upgrade)
    if filtered.empty or not order_data:
        return go.Figure()

    card_order_x = order_data["x"]
    card_order_y = order_data["y"]

    selected_card = None
    if clickData and clickData.get("points"):
        selected_card = clickData["points"][0]

    heatmap = create_heatmap(
        filtered,
        card_order_x,
        card_order_y,
        selected_card,

    )
    
    
    if order_data["sort_order"] == "rarity":
        ## popperly adding lines at every tick should be done in the heatmap function, but for now this is a quick fix
        add_rarity_lines(heatmap, card_order_x, carddatabase)

    x_ticktext, y_ticktext = _hover_ticktext(
        hoverData, card_order_x, card_order_y
    )
    heatmap.update_xaxes(ticktext=x_ticktext, tickvals=card_order_x)
    heatmap.update_yaxes(ticktext=y_ticktext, tickvals=card_order_y)

    return heatmap


def _hover_ticktext(hoverData, card_order_x, card_order_y):
    """Build axis labels with the currently hovered cards emphasized."""
    hovered_card_x = hovered_card_y = None
    if hoverData and hoverData.get("points"):
        hovered_point = hoverData["points"][0]
        hovered_card_x = hovered_point.get("x")
        hovered_card_y = hovered_point.get("y")

    return (
        [
            f"<b>{card}</b>" if card == hovered_card_x else card
            for card in card_order_x
        ],
        [
            f"<b>{card}</b>" if card == hovered_card_y else card
            for card in card_order_y
        ],
    )


@app.callback(
    Output("comparison-heatmap", "figure", allow_duplicate=True),
    Input("comparison-heatmap", "hoverData"),
    State("card-order-store", "data"),
    prevent_initial_call=True,
)
def update_heatmap_hover(hoverData, order_data):
    """Update only heatmap axis labels when the hovered cell changes."""
    if not order_data:
        return no_update

    x_ticktext, y_ticktext = _hover_ticktext(
        hoverData, order_data["x"], order_data["y"]
    )
    figure_patch = Patch()
    figure_patch["layout"]["xaxis"]["ticktext"] = x_ticktext
    figure_patch["layout"]["xaxis"]["tickvals"] = order_data["x"]
    figure_patch["layout"]["yaxis"]["ticktext"] = y_ticktext
    figure_patch["layout"]["yaxis"]["tickvals"] = order_data["y"]
    return figure_patch

    
    
@app.callback(
    Output("pick/winrate", "figure"),
    Input("character-dropdown1", "value"),
    Input("card-select", "value"),
)
def update_pick_winrate(character1, card_select):
    """Update the pick/winrate scatter plot."""

    
    return winrate(card_data, character1, card_select)

@app.callback(
    Output("sankey", "figure"),
    Input("comparison-heatmap", "clickData"),
)
def update_sankey(clickData):
    """Update the Sankey diagram based on the clicked card pair."""
    selected_card = None
    if clickData and clickData.get("points"):
        selected_card = clickData["points"][0]

    return sankey(card_data, selected_card)


if __name__ == "__main__":
    app.run(debug=True)
