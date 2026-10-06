"""Dash entry point for card comparison visualizations."""

import sys
from pathlib import Path

from dash import Dash, Input, Output
import plotly.graph_objects as go

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sls_plotly.data import load_data
from sls_plotly.filtering import add_rarity_lines, filter_data, get_card_order
from sls_plotly.heatmap import create_heatmap
from sls_plotly.layout import create_layout
from sls_plotly.time_series import timeseries
from sls_plotly.winrate import winrate
from sls_plotly.Sankey import sankey



comparison_counts, carddatabase, rarity_sorted_list, card_data = load_data()



card_data["color"] =card_data["color"].str.replace("+1", "", regex=False)




app = Dash(__name__)
app.layout = create_layout(card_data)


@app.callback(
    Output("comparison-heatmap", "figure"),
    Input("character-dropdown1", "value"),
    Input("vs-upgrade-radio", "value"),
    Input("Sort_order", "value"),
    Input("comparison-heatmap", "clickData"),
    Input("comparison-heatmap", "hoverData"),
)
def update_heatmap(character1, vs_upgrade, sort_order, clickData, hoverData):
    """Update the heatmap after a control, click, or hover change."""
    filtered = filter_data(comparison_counts, character1, vs_upgrade)
    if filtered.empty:
        return go.Figure()

    card_order_x, card_order_y = get_card_order(
        filtered,
        vs_upgrade,
        sort_order,
        rarity_sorted_list,
    )
    


    selected_card = None
    if clickData and clickData.get("points"):
        selected_card = clickData["points"][0]

    hovered_card_x = None
    hovered_card_y = None
    if hoverData and hoverData.get("points"):
        hovered_point = hoverData["points"][0]
        hovered_card_x = hovered_point.get("x")
        hovered_card_y = hovered_point.get("y")

    heatmap = create_heatmap(
        filtered,
        card_order_x,
        card_order_y,
        selected_card,
        hovered_card_x,
        hovered_card_y,)
    
    
    if sort_order == "rarity":
        ## popperly adding lines at every tick should be done in the heatmap function, but for now this is a quick fix
        add_rarity_lines(heatmap, card_order_x, carddatabase)
        


    return heatmap

    
    
@app.callback(
    Output("pick/winrate", "figure"),
    Input("character-dropdown1", "value"),
    Input("card-select", "value"),
)
def update_pick_winrate(character1, card_select):
    """Update the pick/winrate scatter plot."""

    
    return winrate(card_data, character1, card_select)

@app.callback(
    Output("Sankey", "figure"),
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
