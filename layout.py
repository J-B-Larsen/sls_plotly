"""Dash layout for the card comparison application."""

from dash import dcc, html

CHARACTERS = ["silent", "watcher", "defect", "ironclad", "colorless"]


def build_graph_title(title):
    return html.P(className="graph-title", children=title)


def create_layout(card_data):
    """Create the controls and graph displayed by the Dash app."""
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
                                                html.Label("Character"),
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
                                                html.Label("vs upgraded cards"),
                                                dcc.RadioItems(
                                                    id="vs-upgrade-radio",
                                                    options=["off", "on"],
                                                    value="off",
                                                    inline=True,
                                                ),
                                            ],
                                            className="filter-control",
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
                                                    value="pickrate",      inline=True,

                                                ),
                                            ],
                                            className="filter-control",
                                        ),
                                    ],
                                    id="controls-panel",
                                ),
                                html.Div(
                                    className="top-row-graphs",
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
                                                    children=[dcc.Graph(id="sankey")],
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
                                            id="card-select",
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
                            children=[
                                html.Div(
                                    className="top-row-graphs",
                                    children=[
                                        html.Div(
                                            className="chart-card timeseries-graph-container",
                                            children=[
                                                build_graph_title(
                                                    "connected scatter plot"
                                                ),
                                                dcc.Graph(id="timeseries"),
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
                                                build_graph_title("character balance"),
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
    )
