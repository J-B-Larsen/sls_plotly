"""Wide-screen overview and linked evidence for changes between versions."""

from dash import dcc, html
from sls_plotly.balance_patches import BUILD_GROUPS, FLOOR_LABELS


def control(label, identifier, options=None, value=None, **kwargs):
    return html.Div([html.Label(label, htmlFor=identifier),
                     dcc.Dropdown(id=identifier, options=options or [], value=value,
                                  clearable=False, **kwargs)], className="bc-control")


def build_balance_tab(card_data, has_patch_context=True):
    pools = {"THE_SILENT": "Silent", "IRONCLAD": "Ironclad", "DEFECT": "Defect", "WATCHER": "Watcher", "COLORLESS": "Colorless"}
    difficulty = [{"label": "Compare 0 and 20", "value": "compare"},
                  {"label": "Ascension 0", "value": 0}, {"label": "Ascension 20", "value": 20}]
    if not has_patch_context:
        difficulty = [{"label": "0 + 20 pooled", "value": "all"}]
    controls = html.Div([
        control("Card pool", "balance-pool", [{"label": v, "value": k} for k, v in pools.items()], "THE_SILENT"),
        control("Release group", "balance-group", [{"label": v, "value": k} for k, v in BUILD_GROUPS.items()], "main"),
        control("Difficulty", "balance-ascension", difficulty, "compare" if has_patch_context else "all"),
        control("Floors", "balance-floor", [{"label": "All floor groups", "value": "all"}] +
                [{"label": "Floors " + label, "value": i} for i, label in enumerate(FLOOR_LABELS)],
                "all", disabled=not has_patch_context),
        control("Card form", "balance-upgrade", [{"label": "Original", "value": 0}, {"label": "Upgraded", "value": 1}], 0),
        control("Before version", "balance-before"),
        control("After version", "balance-after"),
        html.Div([html.Label("Jump to patch note", htmlFor="balance-patch"),
                  dcc.Dropdown(id="balance-patch", options=[], placeholder="Optional patch shortcut", clearable=True)],
                 className="bc-control bc-patch-control"),
    ], className="bc-toolbar", **{"aria-label": "Comparison conditions"})
    charts = []
    for level in (0, 20):
        charts.append(html.Div([
            html.Div([html.H3(f"Ascension {level}", id=f"balance-heading-{level}"),
                      html.Div(id=f"balance-coverage-{level}", className="bc-muted bc-coverage")],
                     className="bc-change-heading"),
            dcc.Graph(id=f"balance-change-{level}", responsive=True, config={"displayModeBar": False}),
        ], id=f"balance-panel-{level}", className="bc-change-panel"))
    overview = html.Section([
        html.Div([
            html.Div([html.H2("Card changes across versions"), html.P(id="balance-comparison-status", className="bc-muted")]),
            dcc.Checklist(id="balance-sparse", options=[{"label": " Show sparse card points", "value": "include"}],
                          value=[], className="bc-sparse"),
        ], className="bc-panel-heading"),
        html.Div([
            html.Span("Contours: card concentration", className="bc-density-key",
                      title="Contours interpolate counts in a 12 by 12 grid. Both difficulty panels use the same bins and colour scale. Only cards with 50 picks at both endpoints enter the density."),
            html.Span("↗ Ten largest changes",
                      title="Ranked by the length of the combined pick-rate and winning-pick-rate change vector. This is not a ranking of card strength or statistical significance."),
            html.Span("★ Selected card", className="bc-selected-key"),
            html.Span("● Click a card"), html.Span("○ <50 picks · excluded from density"),
            html.Span("Same scales · pp = percentage points")], className="bc-key"),
        html.Div(charts, className="bc-change-grid"),
    ], className="bc-panel bc-overview")
    versions = html.Section([
        html.Div([html.H2("Version overview"),
                  html.P("Median absolute pick-rate change · click a point",
               title="Each matched card has equal weight and needs 50 picks at both endpoints. At least five eligible cards are needed per summary. The eligible card set can change across transitions. Hover for counts. Movement is not a score of balance quality.",
               className="bc-muted bc-summary-help")], className="bc-version-heading"),
        dcc.Graph(id="balance-version-overview", responsive=True, config={"displayModeBar": False}),
        html.P(id="balance-version-status", className="bc-muted"),
    ], className="bc-panel bc-versions")
    history = html.Section([
        html.Div([html.H2(id="balance-title",
                          title="Versions are spaced by release order, not elapsed time. Gaps mean no observations."),
                  control("History measure", "balance-metric", [{"label": "Pick rate", "value": "pickrate"},
                          {"label": "Win rate among picks", "value": "winrate"}], "pickrate")], className="bc-panel-heading"),
        dcc.Graph(id="balance-figure", responsive=True, config={"displayModeBar": False}),
    ], className="bc-panel bc-history")
    detail = html.Aside([
        html.Section([control("Inspect card", "balance-card"), html.H2(id="balance-card-title"),
                      html.Div(id="balance-evidence", **{"aria-live": "polite"})], className="bc-panel bc-evidence"),
        html.Section([html.H2("Selected card’s patch notes"),
                      html.Div(id="balance-patch-detail", className="bc-notes")], className="bc-panel"),
    ], className="bc-detail")
    return dcc.Tab(label="Balance over time", value="Balance over time", className="row", children=
        html.Div([controls, html.Div(id="balance-context", className="bc-context"),
                  html.Div([html.Div([overview, html.Div([versions, history], className="bc-linked-row")],
                                     className="bc-main"), detail], className="bc-workspace"),
                  html.P("Changes across versions do not establish a patch’s effect. Winning-pick rates count picks, not distinct runs.",
                         className="bc-footnote")], className="balance-review"))
