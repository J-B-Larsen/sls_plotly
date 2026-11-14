"""Dash layout for the card-comparison application."""

from dash import dcc, html

from sls_plotly import constants


CHARACTERS = ["silent", "watcher", "defect", "ironclad", "colorless"]
UPPERCASE_CHARACTERS = ["THE_SILENT", "WATCHER", "DEFECT", "IRONCLAD", "COLORLESS"]

HEATMAP_UPGRADE_OPTIONS = [
    {"label": "Base", "value": "off"},
    {"label": "Upgraded", "value": "on"},
]
HEATMAP_VIEW_OPTIONS = [
    {"label": "Preference", "value": "preference"},
    {"label": "Version difference", "value": "difference"},
]
HEATMAP_SORT_OPTIONS = ["pickrate", "rarity", "a-z"]
EMPTY_PATCH_NOTES = "## Patch notes viewer\n\nThis is where the patch notes will be displayed."


def _options(values):
    """Convert strings to Dash dropdown options."""
    return [{"label": value, "value": value} for value in values]


def _labeled_control(label, component, *, control_id=None, class_name="filter-control"):
    """Wrap a control with the label/style used by the control panels."""
    properties = {"className": class_name}
    if control_id is not None:
        properties["id"] = control_id
    return html.Div([html.Label(label), component], **properties)


def _version_dropdown(label, component_id, options, value):
    return _labeled_control(
        label,
        dcc.Dropdown(
            id=component_id,
            options=options,
            value=value,
            clearable=False,
        ),
        class_name="filter-control version-comparison-control",
    )


def build_heatmap_controls():
    """Build controls for card-pair preference and version comparison."""
    version_options = [
        {"label": "All versions", "value": "all"},
        *_options(constants.main_versions),
    ]

    return html.Div(
        [
            _labeled_control(
                "Card pool",
                dcc.Dropdown(
                    id="character-dropdown1",
                    options=CHARACTERS,
                    value="silent",
                ),
            ),
            _labeled_control(
                "Picked card version",
                dcc.RadioItems(
                    id="picked-upgrade-radio",
                    options=HEATMAP_UPGRADE_OPTIONS,
                    value="off",
                    inline=True,
                ),
            ),
            _labeled_control(
                "Not picked card version",
                dcc.RadioItems(
                    id="not-picked-upgrade-radio",
                    options=HEATMAP_UPGRADE_OPTIONS,
                    value="off",
                    inline=True,
                ),
            ),
            _labeled_control(
                "View",
                dcc.RadioItems(
                    id="heatmap-view-mode",
                    options=HEATMAP_VIEW_OPTIONS,
                    value="preference",
                    inline=True,
                ),
                control_id="heatmap-view-control",
            ),
            _labeled_control(
                "Version",
                dcc.Dropdown(
                    id="heatmap-preference-version",
                    options=version_options,
                    value="all",
                    clearable=False,
                ),
                control_id="preference-version-control",
            ),
            html.Div(
                [
                    _version_dropdown(
                        "From version",
                        "heatmap-version-from",
                        version_options,
                        constants.main_versions[-2],
                    ),
                    _version_dropdown(
                        "To version",
                        "heatmap-version-to",
                        version_options,
                        constants.main_versions[-1],
                    ),
                ],
                id="version-comparison-controls",
                style={"display": "none"},
            ),
            _labeled_control(
                "Sort order",
                dcc.RadioItems(
                    id="Sort_order",
                    options=HEATMAP_SORT_OPTIONS,
                    value="pickrate",
                    inline=True,
                ),
            ),
        ],
        id="controls-panel",
    )


def build_heatmap_tab():
    """Build the card-pair comparison tab."""
    return dcc.Tab(
        label="Card comparison heatmap",
        value="heatmap",
        className="row",
        children=[
            build_heatmap_controls(),
            html.Div(
                className="heatmap-graphs",
                children=[
                    html.Div(
                        className="chart-card heatmap-graph-container",
                        children=[dcc.Graph(id="comparison-heatmap")],
                    ),
                    html.Div(
                        className="chart-card sankey-graph-container",
                        children=[dcc.Graph(id="parallel-categories")],
                    ),
                ],
            ),
        ],
    )


def build_card_explorer_tab(card_data):
    """Build the card-level pick/win-rate explorer tab."""
    return dcc.Tab(
        label="Card data explorer",
        value="Card data explorer",
        className="row",
        children=[
            html.Div(
                className="chart-card search-control",
                children=[
                    html.H2("Search for a card "),
                    dcc.Dropdown(
                        id="card-select-explorer",
                        options=_options(card_data["name"].unique().tolist()),
                    ),
                ],
            ),
            html.Div(
                className="top-row-graphs",
                children=[
                    html.Div(
                        className="chart-card scatter-graph-container",
                        children=[dcc.Graph(id="pick/winrate")],
                    )
                ],
            ),
        ],
    )


def patch_slider_marks(patches):
    """Format version strings as the patch slider's vertical tick labels."""
    style = {
        "transform": "rotate(90deg)",
        "fontSize": "10px",
        "transformOrigin": "top left",
        "whiteSpace": "nowrap",
        "marginTop": "10px",
    }
    return {
        index: {"label": version, "style": style}
        for index, version in enumerate(patches)
    }


def build_balance_tab(card_data):
    """Build the balance-over-time tab."""
    silent_cards = card_data.loc[card_data["color"] == "silent", "name"].unique().tolist()
    last_patch = len(constants.main_versions) - 1

    controls = html.Div(
        className="controls-panel",
        children=[
            html.Div(
                className="search-control",
                children=[
                    html.H2("Search for a card "),
                    dcc.Dropdown(
                        id="card-select-over-time",
                        options=_options(silent_cards),
                        placeholder="Select a card",
                    ),
                ],
            ),
            _labeled_control(
                "Card pool",
                dcc.Dropdown(
                    id="character-dropdown_connected_scatterplot",
                    options=UPPERCASE_CHARACTERS,
                    value="THE_SILENT",
                ),
            ),
            _labeled_control(
                "Patch data",
                dcc.RadioItems(
                    id="patch-data-dropdown",
                    options=["main", "beta", "all"],
                    value="main",
                ),
            ),
        ],
    )

    plots = html.Div(
        className="top-row-graphs balance-over-time-graphs",
        children=[
            html.Div(
                className="connected-scatterplot-column",
                children=[
                    html.Div(
                        className="connected_scatterplot-container",
                        children=[dcc.Graph(id="connected_scatterplot")],
                    ),
                    dcc.RangeSlider(
                        id="patch-range",
                        min=0,
                        max=last_patch,
                        step=1,
                        value=[last_patch, last_patch],
                        marks=patch_slider_marks(constants.main_versions),
                    ),
                ],
            ),
            html.Div(
                className="chart-card stack-graph-container",
                children=[
                    dcc.Markdown(
                        id="patch-notes-card",
                        className="patch-note-viewer-container",
                        children=EMPTY_PATCH_NOTES,
                    )
                ],
            ),
        ],
    )

    return dcc.Tab(
        label="Balance over time",
        value="Balance over time",
        className="row",
        children=[controls, plots],
    )


def build_character_balance_tab():
    """Build the existing character-balance placeholder tab."""
    return dcc.Tab(
        label="Character balance ",
        value="Character balance ",
        className="row",
        children=[
            html.Div(
                className="top-row-graphs",
                children=[
                    html.Div(
                        className="chart-card table-graph-container",
                        children=[dcc.Graph(id="character")],
                    )
                ],
            )
        ],
    )


def create_layout(card_data):
    """Create the application layout."""
    return html.Div(
        id="app-container",
        children=[
            dcc.Store(id="card-order-store"),
            html.Div(id="top-row", children=[html.H1("Slay the Spire Card balance analysis")]),
            dcc.Tabs(
                [
                    build_heatmap_tab(),
                    build_card_explorer_tab(card_data),
                    build_balance_tab(card_data),
                    build_character_balance_tab(),
                ]
            ),
        ],
    )
