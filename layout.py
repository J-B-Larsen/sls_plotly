"""Dash layout for the card-comparison application."""

from dash import dcc, html

from sls_plotly import constants
from sls_plotly.pair_history import VERSION_HISTORY_NOTE
from sls_plotly.pair_context import CONTEXT_OPTIONS, progression_label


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



def _hp_marks(bucket_size, bucket_count):
    """Return sparse HP labels for the shared context range slider."""
    last_bucket = bucket_count - 1
    buckets_per_mark = max(1, round(20 / bucket_size))
    indices = {0, last_bucket}
    indices.update(range(buckets_per_mark - 1, bucket_count, buckets_per_mark))
    return {
        index: str((index + 1) * bucket_size)
        for index in sorted(indices)
    }


def build_context_controls(context):
    """Build shared filters for the heatmap and pair-context views."""
    act_segments = context["act_segments"]
    max_segment = len(act_segments) - 1
    max_hp_bucket = context["hp_bucket_count"] - 1

    progression_marks = {
        index: progression_label(index, first_floor, last_floor)
        for index, (first_floor, last_floor) in enumerate(act_segments)
    }
    hp_marks = _hp_marks(context["hp_bucket_size"], context["hp_bucket_count"])

    return html.Div(
        [
            _labeled_control(
                "Ascension",
                dcc.RadioItems(
                    id="context-ascension",
                    options=[
                        {"label": "All", "value": "all"},
                        *[
                            {"label": f"A{ascension}", "value": ascension}
                            for ascension in context["ascensions"]
                        ],
                    ],
                    value="all",
                    inline=True,
                ),
                class_name="context-control context-ascension-control",
            ),
            _labeled_control(
                "Run progression",
                dcc.RangeSlider(
                    id="context-progression",
                    min=0,
                    max=max_segment,
                    step=1,
                    value=[0, max_segment],
                    marks=progression_marks,
                    allowCross=False,
                ),
                class_name="context-control context-range-control",
            ),
            _labeled_control(
                "Current HP",
                dcc.RangeSlider(
                    id="context-hp",
                    min=0,
                    max=max_hp_bucket,
                    step=1,
                    value=[0, max_hp_bucket],
                    marks=hp_marks,
                    allowCross=False,
                ),
                class_name="context-control context-range-control",
            ),
            html.Button("Reset context", id="context-reset", n_clicks=0),
        ],
        className="controls-panel context-controls-panel",
    )


def build_heatmap_tab(context):
    """Build the card-pair comparison tab."""
    return dcc.Tab(
        label="Card comparison heatmap",
        value="heatmap",
        className="row",
        children=[
            build_heatmap_controls(),
            dcc.Store(id="heatmap-context-filters", data={}),
            build_context_controls(context),
            html.Div(
                className="heatmap-graphs",
                children=[
                    html.Div(
                        className="chart-card heatmap-graph-container",
                        children=[dcc.Graph(id="comparison-heatmap")],
                    ),
                    html.Div(
                        className="heatmap-rhs",
                        children=[
                            html.Div(
                                className="chart-card pair-context-container",
                                children=[
                                    _labeled_control(
                                        "Context",
                                        dcc.RadioItems(
                                            id="pair-context-dimension",
                                            options=CONTEXT_OPTIONS,
                                            value="progression",
                                            inline=True,
                                        ),
                                        class_name="pair-context-control",
                                    ),
                                    dcc.Graph(id="pair-context"),
                                ],
                            ),
                            html.Div(
                                className="chart-card pair-history-container",
                                children=[
                                    dcc.Graph(id="pair-version-history"),
                                    html.Div(
                                        VERSION_HISTORY_NOTE,
                                        className="pair-history-note",
                                    ),
                                ],
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(
                className="chart-card opponent-profile-container",
                children=[dcc.Graph(id="opponent-profile")],
            ),
        ],
    )


def build_card_explorer_tab(card_data, context):
    """Build the linked card-level pick/win-rate explorer tab."""
    ascension_options = [
        {"label": "All", "value": "all"},
        *[
            {"label": f"A{ascension}", "value": ascension}
            for ascension in context["ascensions"]
        ],
    ]

    controls = html.Div(
        className="controls-panel card-explorer-controls",
        children=[
            _labeled_control(
                "Card",
                dcc.Dropdown(
                    id="card-select-explorer",
                    options=_options(card_data["name"].unique().tolist()),
                    placeholder="Search for a card",
                ),
                class_name="search-control",
            ),
            _labeled_control(
                "Ascension",
                dcc.RadioItems(
                    id="explorer-ascension",
                    options=ascension_options,
                    value="all",
                    inline=True,
                ),
                class_name="filter-control",
            ),
            html.Button(
                "Reset context brush",
                id="explorer-context-reset",
                n_clicks=0,
            ),
            html.Div(
                id="explorer-context-label",
                className="explorer-context-label",
            ),
        ],
    )

    scatter_card = html.Div(
        className="chart-card scatter-graph-container",
        children=[
            html.H3(
                "Card Pick Rate vs Win Rate",
                className="card-explorer-plot-title",
            ),
            html.Div(
                className="card-explorer-plot-grid",
                children=[
                    dcc.Graph(
                        id="pickrate-horizon",
                        className="pickrate-horizon-graph",
                        config={"displayModeBar": False},
                    ),
                    html.Div(className="horizon-corner-spacer"),
                    dcc.Graph(
                        id="pick/winrate",
                        className="card-scatter-graph",
                    ),
                    dcc.Graph(
                        id="winrate-horizon",
                        className="winrate-horizon-graph",
                        config={"displayModeBar": False},
                    ),
                ],
            ),
        ],
    )

    context_card = html.Div(
        className="chart-card card-context-grid-container",
        children=[
            dcc.Graph(
                id="card-context-heatmap",
                config={"modeBarButtonsToRemove": ["lasso2d"]},
            )
        ],
    )

    charts = html.Div(
        className="card-explorer-graphs",
        children=[scatter_card, context_card],
    )

    return dcc.Tab(
        label="Card data explorer",
        value="Card data explorer",
        className="row",
        children=[
            dcc.Store(id="explorer-context-store"),
            controls,
            charts,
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


def create_layout(card_data, context):
    """Create the application layout."""
    return html.Div(
        id="app-container",
        children=[
            dcc.Store(id="card-order-store"),
            html.Div(id="top-row", children=[html.H1("Slay the Spire Card balance analysis")]),
            dcc.Tabs(
                [
                    build_heatmap_tab(context),
                    build_card_explorer_tab(card_data, context),
                    build_balance_tab(card_data),
                    build_character_balance_tab(),
                ]
            ),
        ],
    )
