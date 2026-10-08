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
                        style={
                            "width": "250px",
                            "display": "inline-block",
                            "margin-right": "20px",
                        },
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
                        style={
                            "width": "250px",
                            "display": "inline-block",
                            "margin-right": "20px",
                        },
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
                        style={
                            "width": "250px",
                            "display": "inline-block",
                            "margin-right": "20px",
                        },
                    ),
                ]
            ),
            html.Div(
                className="row",
                id="top-row-graphs",
                style={
                    "display": "flex",
                    "gap": "50px",
                    "alignItems": "flex-start",
                },
                children=[
                    html.Div(
                        className="heatmap-graph-container",
                        style={"flex": "1", "minWidth": "0"},
                        children=[dcc.Graph(id="comparison-heatmap")],
                    ),
                    html.Div(
                        className="column",
                        style={"flex": "1", "minWidth": "0", "display": "flex", "flexDirection": "column"},
                        children=[
                            html.Div(
                                className="scatter-graph-container",
                                style={"flex": "1", "minWidth": "0"},
                                children=[
                                    html.Div(
                                        className="pick/winrate-graph-container",
                                        children=[dcc.Graph(id="pick/winrate")],
                                    ),
                                ],
                            ),
                            html.Div(
                                className="Sankey-container",
                                style={"flex": "1", "minWidth": "0"},
                                children=[
                                    html.Div(
                                        className="Sankey-graph-container",
                                        children=[dcc.Graph(id="Sankey")],
                                    ),
                                ],
                            ),
                        ],
                    ),
                ],
            ),
        ]
    )
