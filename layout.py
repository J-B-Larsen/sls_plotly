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
                    html.H1("Slay the Spire Card Comparisons"),
                ],
                id="top-row",
            ),
            html.Div(
                children=[
                    html.Div(
                        id="header-container",
                        children=[
                            build_graph_title("search for a card"),
                        ],
                    ),
                    dcc.Dropdown(
                        id="card-select",
                        options=[
                            {"label": i, "value": i}
                            for i in card_data["name"].unique().tolist()
                        ],
                    ),
                ],
                className="search-control",
            ),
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
                                options=["off", "on"],
                                value="off",
                                id="vs-upgrade-radio",
                            ),
                        ],
                        className="filter-control",
                    ),
                    html.Div(
                        [
                            html.Label("Sort_order"),
                            dcc.RadioItems(
                                options=["a-z", "rarity", "pickrate"],
                                value="a-z",
                                id="Sort_order",
                            ),
                        ],
                        className="filter-control",
                    ),
                ],
                id="controls-panel",
            ),
            html.Div(
                dcc.Tabs(
                    [
                        dcc.Tab(
                            label="Main Dashboard",
                            value="main",
                            width="40%",
                            className="row",

                            children=[
                                html.Div(
                                    children=[
                                        html.Div(
                                            className="chart-card heatmap-graph-container",
                                            children=[
                                                dcc.Graph(id="comparison-heatmap")
                                            ],
                                        ),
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
                        dcc.Tab(
                            label="test",
                            value="test",
                            width="40%",
                            className="row",
                            children=[
                                html.Div(
                                    className="chart-card scatter-graph-container",
                                    children=[
                                        html.Div(
                                            className="pick-winrate-graph-container",
                                            children=[dcc.Graph(id="pick/winrate")],
                                        ),
                                    ],
                                ),
                                html.Div(
                                    className="chart-card sankey-container",
                                    children=[
                                        html.Div(
                                            className="sankey-graph-container",
                                            children=[dcc.Graph(id="Sankey")],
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
