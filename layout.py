"""Dash layout for the card comparison application."""

from dash import dcc, html
import sls_plotly.constants as constants


CHARACTERS = ["silent", "watcher", "defect", "ironclad", "colorless"]
UPPERCASE_CHARACTERS = ["THE_SILENT", "WATCHER", "DEFECT", "IRONCLAD", "COLORLESS"]



def build_graph_title(title):
    return html.P(className="graph-title", children=title)


def create_layout(card_data):
    """Create the controls and graph displayed by the Dash app."""
    heatmap_version_options = [
        {"label": "All versions", "value": "all"},
        *[{"label": version, "value": version} for version in constants.main_versions],
    ]

    return html.Div(
        [
            dcc.Store(id="card-order-store"),
            html.Div(
                children=[
                    html.H1("Slay the Spire Card balance analysis"),
                ],
                id="top-row",
            ),
            html.Div(
                dcc.Tabs(
                    [
                        dcc.Tab(
                            label="Card comparison heatmap",
                            value="heatmap",
                            className="row",
                            children=[
                                html.Div(
                                    [
                                        html.Div(
                                            [
                                                html.Label("Card pool"),
                                                dcc.Dropdown(
                                                    options=CHARACTERS,
                                                    value="silent",
                                                    id="character-dropdown1",
                                                ),
                                            ],
                                            className="filter-control",
                                        ),
                                        html.Div(
                                            [
                                                html.Label("Picked card version"),
                                                dcc.RadioItems(
                                                    id="picked-upgrade-radio",
                                                    options=[
                                                        {"label": "Base", "value": "off"},
                                                        {"label": "Upgraded", "value": "on"},
                                                    ],
                                                    value="off",
                                                    inline=True,
                                                ),
                                            ],
                                            className="filter-control",
                                        ),
                                        html.Div(
                                            [
                                                html.Label("Not picked card version"),
                                                dcc.RadioItems(
                                                    id="not-picked-upgrade-radio",
                                                    options=[
                                                        {"label": "Base", "value": "off"},
                                                        {"label": "Upgraded", "value": "on"},
                                                    ],
                                                    value="off",
                                                    inline=True,
                                                ),
                                            ],
                                            className="filter-control",
                                        ),
                                        html.Div(
                                            [
                                                html.Label("View"),
                                                dcc.RadioItems(
                                                    id="heatmap-view-mode",
                                                    options=[
                                                        {"label": "Preference", "value": "preference"},
                                                        {"label": "Version difference", "value": "difference"},
                                                    ],
                                                    value="preference",
                                                    inline=True,
                                                ),
                                            ],
                                            id="heatmap-view-control",
                                            className="filter-control",
                                        ),
                                        html.Div(
                                            [
                                                html.Label("Version"),
                                                dcc.Dropdown(
                                                    id="heatmap-preference-version",
                                                    options=heatmap_version_options,
                                                    value="all",
                                                    clearable=False,
                                                ),
                                            ],
                                            id="preference-version-control",
                                            className="filter-control",
                                        ),
                                        html.Div(
                                            [
                                                html.Div(
                                                    [
                                                        html.Label("From version"),
                                                        dcc.Dropdown(
                                                            id="heatmap-version-from",
                                                            options=heatmap_version_options,
                                                            value=constants.main_versions[-2],
                                                            clearable=False,
                                                        ),
                                                    ],
                                                    className="filter-control version-comparison-control",
                                                ),
                                                html.Div(
                                                    [
                                                        html.Label("To version"),
                                                        dcc.Dropdown(
                                                            id="heatmap-version-to",
                                                            options=heatmap_version_options,
                                                            value=constants.main_versions[-1],
                                                            clearable=False,
                                                        ),
                                                    ],
                                                    className="filter-control version-comparison-control",
                                                ),
                                            ],
                                            id="version-comparison-controls",
                                            style={"display": "none"},
                                        ),
                                        html.Div(
                                            [
                                                html.Label("Sort_order"),
                                                dcc.RadioItems(
                                                    id="Sort_order",
                                                    options=[
                                                        "pickrate",
                                                        "rarity",
                                                        "a-z",
                                                    ],
                                                    value="pickrate",
                                                    inline=True,
                                                ),
                                            ],
                                            className="filter-control",
                                        ),
                                    ],
                                    id="controls-panel",
                                ),
                                html.Div(
                                    className="heatmap-graphs",
                                    children=[
                                        html.Div(
                                            className="chart-card heatmap-graph-container",
                                            children=[
                                                dcc.Graph(id="comparison-heatmap")
                                            ],
                                        ),
                                        html.Div(
                                            className="chart-card sankey-graph-container",
                                            children=[
                                                html.Div(
                                                    className="sankey-graph-container",
                                                    children=[dcc.Graph(id="parallel-categories")],
                                                ),
                                            ],
                                        ),
                                    ],
                                ),
                            ],
                        ),
                        dcc.Tab(
                            label="Card data explorer",
                            value="Card data explorer",
                            className="row",
                            children=[
                                html.Div(
                                    children=[
                                        html.Div(
                                            children=[
                                                html.H2("Search for a card "),
                                            ],
                                        ),
                                        dcc.Dropdown(
                                            id="card-select-explorer",
                                            options=[
                                                {"label": i, "value": i}
                                                for i in card_data["name"]
                                                .unique()
                                                .tolist()
                                            ],
                                        ),
                                    ],
                                    className="chart-card search-control",
                                ),
                                html.Div(
                                    children=[
                                        html.Div(
                                            className="top-row-graphs",
                                            children=[
                                                html.Div(
                                                    className="chart-card scatter-graph-container",
                                                    children=[
                                                        dcc.Graph(id="pick/winrate")
                                                    ],
                                                ),
                                            ],
                                        ),
                                    ],
                                ),
                            ],
                        ),
                        dcc.Tab(
                            label="Balance over time",
                            value="Balance over time",
                            className="row",
                            children=[html.Div(
                                            children=[
                                                html.Div(
                                                    children=[
                                                        html.H2("Search for a card "),
                                                        dcc.Dropdown(
                                                            id="card-select-over-time",
                                                            options=[
                                                                {"label": i, "value": i}
                                                                for i in card_data.loc[
                                                                    card_data["color"] == "silent",
                                                                    "name",
                                                                ]
                                                                .unique()
                                                                .tolist()
                                                            ],
                                                            placeholder="Select a card",
                                                        ),
                                                    ],
                                                    className="search-control",
                                                ),
                                                html.Div(
                                                [
                                                    html.Label("Card pool"),
                                                    dcc.Dropdown(
                                                        options=UPPERCASE_CHARACTERS,
                                                        value="THE_SILENT",
                                                        id="character-dropdown_connected_scatterplot",
                                                    ),
                                                ],
                                                className="filter-control",
                                                ),
                                                html.Div(
                                                [
                                                    html.Label("Patch data"),
                                                    dcc.RadioItems(
                                                        options=["main", "beta","all"],
                                                        value="main",
                                                        id="patch-data-dropdown",

                                                    ),
                                                    
                                                ],
                                                className="filter-control",
                                                ),
                                            ],
                                            className="controls-panel",
                                            
                                        ),
                                html.Div(
                                    className="top-row-graphs balance-over-time-graphs",
                                    children=[
                                        html.Div(
                                            className="connected-scatterplot-column",
                                            children=[
                                                html.Div(
                                                    className="connected_scatterplot-container",
                                                    children=[
                                                        dcc.Graph(id="connected_scatterplot"),
                                                    ],
                                                ),
                                                dcc.RangeSlider(
                                                    id="patch-range",
                                                    min=0,
                                                    max=len(constants.build_versions) - 1,
                                                    step=1,
                                                    value=[len(constants.build_versions) - 1, len(constants.build_versions) - 1],
                                                    marks={
                                                        i: {
                                                            "label": constants.build_versions[i],
                                                            "style": {
                                                                "transform": "rotate(90deg)",
                                                                "fontSize": "10px",
                                                                "transformOrigin": "top left",
                                                                "whiteSpace": "nowrap",
                                                                "marginTop": "10px",
                                                            },
                                                        }
                                                        for i in range(len(constants.build_versions))
                                                    },
                                                ),
                                            ],
                                        ),
                                        html.Div(
                                            className="chart-card stack-graph-container",
                                            
                                            children=[
                                                dcc.Markdown(id="patch-notes-card", className="patch-note-viewer-container", children=
                                                    "## Patch notes viewer\n\nThis is where the patch notes will be displayed."
                                                ),
                                            ],
                                        ),
                                        
                                    ],
                                ),
                            ],
                        ),
                        dcc.Tab(
                            label="Character balance ",
                            value="Character balance ",
                            className="row",
                            children=[
                                html.Div(
                                    className="top-row-graphs",
                                    children=[
                                        html.Div(
                                            className="chart-card table-graph-container",
                                            children=[
                                                dcc.Graph(id="character"),
                                            ],
                                        ),
                                    ],
                                ),
                            ],
                        ),
                    ]
                ),
            ),
        ],
        id="app-container",
    )
