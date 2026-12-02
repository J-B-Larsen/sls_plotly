"""Dash layout for the card-comparison application."""

from dash import dcc, html

from sls_plotly import constants
from sls_plotly.balance_patches import BUILD_GROUPS, FLOOR_LABELS, card_label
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
    """Format version labels below the range slider."""
    style = {
        "transform": "rotate(90deg)",
        "fontSize": "10px",
        "transformOrigin": "top left",
        "whiteSpace": "nowrap",
        "top": "16px",
        "marginLeft": "8px",
    }
    return {
        index: {"label": version, "style": style}
        for index, version in enumerate(patches)
    }


def _balance_control(label, component):
    return html.Div(
        [html.Label(label, htmlFor=component.id), component],
        className="balance-filter",
    )


def _balance_radio(label, identifier, options, value):
    return html.Fieldset([
        html.Legend(label),
        dcc.RadioItems(id=identifier, options=options, value=value, inline=True, className="balance-segments"),
    ], className="balance-choice")


def build_balance_tab(card_data, has_patch_context=True):
    """Keep the patch overview and selected-card evidence visible together."""
    silent_cards = sorted({name.removesuffix("+1") for name in card_data.loc[card_data["color"] == "silent", "name"]})
    last_patch = len(constants.main_versions) - 1
    pools = {"THE_SILENT": "Silent", "IRONCLAD": "Ironclad", "DEFECT": "Defect", "WATCHER": "Watcher", "COLORLESS": "Colorless"}
    ascensions = [{"label": "0", "value": 0}, {"label": "20", "value": 20},
                  {"label": "Compare 0 and 20", "value": "compare"}]
    if not has_patch_context:
        ascensions = [{"label": "0 + 20 pooled only", "value": "all"}]
    controls = html.Section([
        html.Div([
            _balance_control("Card pool", dcc.Dropdown(id="balance-pool", value="THE_SILENT", clearable=False,
                options=[{"label": label, "value": pool} for pool, label in pools.items()])),
            _balance_control("Release group", dcc.Dropdown(id="balance-group", value="main", clearable=False,
                options=[{"label": label, "value": group} for group, label in BUILD_GROUPS.items()])),
            _balance_control("Floors", dcc.Dropdown(id="balance-floor", value="all", clearable=False,
                disabled=not has_patch_context,
                options=[{"label": "All floor groups", "value": "all"}] + [
                    {"label": "Floors " + label, "value": index} for index, label in enumerate(FLOOR_LABELS)])),
        ], className="balance-filters"),
        html.Div([
            html.Label("Patch to investigate", htmlFor="balance-range"),
            dcc.RangeSlider(id="balance-range", min=0, max=last_patch, step=1, value=[0, last_patch],
                            marks={}, allowCross=False, allow_direct_input=False),
            html.Span(id="balance-window"),
        ], className="balance-range-filter"),
        html.Div([
            _balance_radio("Difficulty (Ascension)", "balance-ascension", ascensions,
                           "compare" if has_patch_context else "all"),
            _balance_radio("Measure for both charts", "balance-metric", [
                {"label": "Pick rate", "value": "pickrate"},
                {"label": "Win rate among picks", "value": "winrate"}], "pickrate"),
            _balance_radio("Card form", "balance-upgrade", [
                {"label": "Original", "value": 0}, {"label": "Upgraded", "value": 1}], 0),
        ], className="balance-shared-choices"),
    ], className="balance-toolbar", **{"aria-label": "Shared analysis filters"})

    ranking = html.Section([
        html.H2(id="balance-ranking-title"),
        html.P(id="balance-rank-caption", className="balance-muted"),
        html.Div(dcc.Graph(id="balance-ranking", responsive=True,
                          config={"displayModeBar": False, "scrollZoom": False, "doubleClick": False}),
                 className="balance-ranking-scroll"),
    ], className="balance-panel balance-ranking-panel", **{"aria-label": "Card changes around the selected patch"})

    history = html.Section([
        html.Div([
            html.H2(id="balance-title", **{"aria-live": "polite"}),
            html.Div(_balance_control("Inspect card", dcc.Dropdown(
                id="balance-card", options=[{"label": card, "value": card} for card in silent_cards],
                value="Backflip", clearable=False)), className="balance-card-picker"),
        ], className="balance-history-heading"),
        dcc.Graph(id="balance-figure", responsive=True,
                  config={"displayModeBar": False, "scrollZoom": False, "doubleClick": False}),
        html.P("Release order, not elapsed time. Gaps = no data.",
               className="balance-muted balance-axis-note"),
    ], className="balance-panel balance-history-panel")

    evidence = html.Section([
        html.H2(id="balance-evidence-title"),
        html.Div(id="balance-comparison", className="balance-table"),
        html.P(id="balance-count-definition", className="balance-muted"),
    ], className="balance-panel balance-evidence")
    notes = html.Section([
        html.H2("Selected card’s updates in range"),
        html.Div(id="balance-patch-detail", className="balance-patch-detail"),
    ], className="balance-panel balance-note-panel")
    vector = html.Section([
        html.H2("Patch changes across selected range"),
        html.P(
            "Uses the shared filters and the selected version-range endpoints.",
            className="balance-muted",
        ),
        html.Div(id="vector-status", className="vector-status", **{"aria-live": "polite"}),
        html.Div(
            dcc.Graph(
                id="patch-vector",
                responsive=True,
                config={"displayModeBar": True, "scrollZoom": False},
            ),
            className="vector-graph-card",
        ),
        html.P(
            "Each vector shows: horizontal = change in pick rate, "
            "vertical = change in win rate among picks.",
            className="vector-footnote",
        ),
    ], className="balance-panel balance-vector-panel")

    return dcc.Tab(label="Balance over time", value="Balance over time", className="row", children=html.Div([
        controls,
        html.Div([
            html.Span(id="balance-context"),
            html.Span("Data coverage: Ascension 0 and 20 only." if has_patch_context
                      else "This data copy has pooled difficulty and floor counts only."),
        ], className="balance-context-bar"),
        html.Div(id="balance-comparison-status", className="balance-comparison-status", **{"aria-live": "polite"}),
        html.Div([
            html.Div([ranking, evidence], className="balance-overview"),
            html.Div([history, notes], className="balance-detail"),
        ], className="balance-workspace"),
        vector,
        html.P("Observed differences do not establish that a patch caused a change.", className="balance-footnote"),
    ], className="balance-dashboard"))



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


def create_layout(card_data, context, has_patch_context=True):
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
                    build_balance_tab(card_data, has_patch_context),
                ]
            ),
        ],
    )
