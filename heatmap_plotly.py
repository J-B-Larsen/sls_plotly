"""Dash entry point for card comparison visualizations."""

import argparse
import sys
from datetime import datetime
from pathlib import Path
import pandas as pd


from dash import Dash, Input, Output, State
import plotly.graph_objects as go

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sls_plotly import constants, heatmap
from sls_plotly.data_provider import create_data_provider
from sls_plotly.filtering import add_rarity_lines, get_card_order
from sls_plotly.heatmap import create_heatmap
from sls_plotly.layout import create_layout
from sls_plotly.winrate import winrate
from sls_plotly.Parallel import parallel
from sls_plotly.Connected_scatterplot import create_connected_scatterplot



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
    data_source = args.datasource
else:
    provider = create_data_provider("smalldataset")
    data_source = "smalldataset"

carddatabase, rarity_sorted_list, card_data, patch_notes = provider.get_card_data()



card_data["color"] =card_data["color"].str.replace("+1", "", regex=False)

app = Dash(__name__)
app.layout = create_layout(card_data)


"""@app.callback(
    Output("character", "figure"),
    Input("character", "id"),
)
def update_character_performance(_graph_id):
    return character_performance(performance_data)
"""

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


def selected_version(value):
    """Translate the UI's All versions option to the provider convention."""
    return None if value == "all" else value


def version_label(value):
    return "All versions" if value == "all" else value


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
    character1, picked_upgrade, not_picked_upgrade, sort_order, mode, preference_version
):
    """Calculate card ordering only when an ordering input changes."""
    versions = selected_version(preference_version) if mode == "preference" else None
    filtered = provider.get_comparison_data(
        character1, picked_upgrade, not_picked_upgrade, versions=versions
    )
    card_order_x, card_order_y = get_card_order(
        filtered,
        not_picked_upgrade,
        sort_order,
        rarity_sorted_list,
    )

    return {
        "character": character1,
        "picked_upgrade": picked_upgrade,
        "not_picked_upgrade": not_picked_upgrade,
        "sort_order": sort_order,
        "x": card_order_x,
        "y": card_order_y,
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
    order_data, clickData, mode, preference_version, from_version, to_version
):
    """Update the heatmap using the cached card order."""
    if not order_data:
        return go.Figure()

    comparison_args = (
        order_data["character"],
        order_data["picked_upgrade"],
        order_data["not_picked_upgrade"],
    )
    if mode == "difference":
        from_data = provider.get_comparison_data(
            *comparison_args, versions=selected_version(from_version)
        )
        to_data = provider.get_comparison_data(
            *comparison_args, versions=selected_version(to_version)
        )
        filtered = from_data.merge(
            to_data,
            on=["picked", "not_picked"],
            how="outer",
            suffixes=("_from", "_to"),
        ).rename(
            columns={
                "pickrate_from": "from_pickrate",
                "pickrate_to": "to_pickrate",
                "times_picked_then_offered_from": "from_sample_size",
                "times_picked_then_offered_to": "to_sample_size",
            }
        )
        filtered[["from_sample_size", "to_sample_size"]] = filtered[
            ["from_sample_size", "to_sample_size"]
        ].fillna(0)
        filtered["times_picked_then_offered"] = filtered[
            ["from_sample_size", "to_sample_size"]
        ].min(axis=1)
        filtered["pickrate"] = (
            filtered["to_pickrate"] - filtered["from_pickrate"]
        ) * 100
    else:
        filtered = provider.get_comparison_data(
            *comparison_args, versions=selected_version(preference_version)
        )

    if filtered.empty and mode != "difference":
        return go.Figure()

    card_order_x = order_data["x"]
    card_order_y = order_data["y"]

    selected_card = None
    if mode == "preference" and clickData and clickData.get("points"):
        point = clickData["points"][0]
        if point.get("curveNumber") == 2:
            selected_card = point

    heatmap = create_heatmap(
        filtered,
        card_order_x,
        card_order_y,
        selected_card,
        mode=mode,
        from_version=version_label(from_version),
        to_version=version_label(to_version),
    )
    
    
    if order_data["sort_order"] == "rarity":
        ## popperly adding lines at every tick should be done in the heatmap function, but for now this is a quick fix
        add_rarity_lines(heatmap, card_order_x, carddatabase)

    return heatmap

    
    
@app.callback(
    Output("pick/winrate", "figure"),
    Input("character-dropdown1", "value"),
    Input("card-select-explorer", "value"),
)
def update_pick_winrate(character1, card_select):
    """Update the pick/winrate scatter plot."""

    
    return winrate(card_data, character1, card_select)

@app.callback(
    Output("parallel-categories", "figure"),
    Input("comparison-heatmap", "clickData"),
    Input("heatmap-view-mode", "value"),
)
def update_parallel(clickData, mode):
    """Update the parallel categories diagram based on the clicked card pair."""
    if mode != "preference" or not clickData or not clickData.get("points"):
        return go.Figure()

    selected_card = clickData["points"][0]
    if selected_card.get("curveNumber") != 2:
        return go.Figure()

    return parallel(card_data, selected_card)


@app.callback(
    Output("card-select-over-time", "options"),
    Output("card-select-over-time", "value"),
    Input("character-dropdown_connected_scatterplot", "value"),
    State("card-select-over-time", "value"),
)
def update_over_time_card_options(character, selected_card):
    """Limit the over-time card selector to the selected card pool."""
    color = character.lower()
    if color == "the_silent":
        color = "silent"

    cards = (
        card_data.loc[card_data["color"] == color, "name"]
        .drop_duplicates()
        .tolist()
    )
    options = [{"label": card, "value": card} for card in cards]
    if selected_card not in cards:
        selected_card = None
    return options, selected_card


@app.callback(
    Output("connected_scatterplot", "figure"),
    Input("patch-range", "value"),
    Input("card-select-over-time", "value"),
    Input("character-dropdown_connected_scatterplot", "value"),
    Input("patch-data-dropdown", "value")
)
def update_connected_scatterplot(patch_range, card_select, character, patches):
    """Update the connected scatter plot."""
    patch_data = provider.get_comparison_per_patch(character,build_versions=patches)
    
    
    return create_connected_scatterplot(patch_data, patch_range=patch_range, card_select=card_select, build_versions=patches)


@app.callback(
    Output("patch-range", "marks"),
    Output("patch-range", "value"),
    Output("patch-range", "max"),
    Input("patch-data-dropdown", "value")
)
def update_patch_slider(patch_type):

    if patch_type == "main":
        patches = constants.main_versions
    elif patch_type == "beta":
        patches = constants.beta_versions
    else:
        patches = constants.build_versions

    max_patch = len(patches) - 1

    marks = {
        i: {
            "label": patches[i],
            "style": {
                "transform": "rotate(90deg)",
                "fontSize": "10px",
                "transformOrigin": "top left",
                "whiteSpace": "nowrap",
                "marginTop": "10px",
            },
        }
        for i in range(len(patches))
    }

    value = [max_patch, max_patch]

    return marks, value, max_patch
    


@app.callback(
    Output("patch-notes-card", "children"),
    Input("card-select-over-time", "value")
)
def update_patch_notes(card_select):
    """Update the patch notes viewer based on the selected card."""
    if card_select is None:
        return "## Patch notes viewer\n\nThis is where the patch notes will be displayed."
    
    # Filter the patch_notes DataFrame for the selected card
    patch_notes_filtered = patch_notes[patch_notes['name'] == card_select]
    
    
    if patch_notes_filtered.empty:
        return f"## Patch notes for {card_select}\n\nNo patch notes available for this card."
    
    # Create a markdown string with the patch notes
    patch_notes_md = f"## Patch notes for {card_select}\n\n"
    number_of_patches = len(patch_notes_filtered)
    for n in range(number_of_patches):
        patch_notes_md += f"### Patch {patch_notes_filtered['changes'].iloc[n]['patch']}\n"
        patch_notes_md += f"Release Date: {patch_notes_filtered['changes'].iloc[n]['release_date']}\n\n"
        for line in patch_notes_filtered['changes'].iloc[n]['lines']:
            patch_notes_md += f"- {line}\n"
    
    
    return patch_notes_md




if __name__ == "__main__":
    app.run(debug=True)
