"""Two-dimensional card change vectors between two recorded patches."""

from html import escape

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import ALL, Input, Output, ctx, dcc, no_update

from sls_plotly import constants
from sls_plotly.balance_callbacks import selected_tables
from sls_plotly.balance_patches import ASCENSION_STYLES, empty_chart
from sls_plotly.comparison import MIN_OBSERVATIONS


def _patch_vector_graph(figure, panel=0):
    return dcc.Graph(
        id={"type": "balance-scatter", "panel": panel}, figure=figure,
        responsive=True,
        config={"displayModeBar": True, "scrollZoom": False},
    )


def patch_vector_figures(tables, from_patch, to_patch, upgrade, card=None, pool=None):
    """Build one panel per difficulty with a common, data-driven viewport."""
    changes = {}
    viewport_points = []
    metrics = ["pickrate", "winrate"]
    for level, data in tables.items():
        cards = data[data["card"].str.endswith("+1") == bool(upgrade)].set_index("card")
        before = cards.loc[cards["patch"] == from_patch]
        after = cards.loc[cards["patch"] == to_patch]
        delta = (after[metrics] - before[metrics]).replace([np.inf, -np.inf], np.nan).dropna()
        reliable = (before["total_picks"] > MIN_OBSERVATIONS) & (after["total_picks"] > MIN_OBSERVATIONS)
        viewport_points.append(delta.loc[reliable.reindex(delta.index)])
        delta.index = delta.index.str.removesuffix("+1")
        changes[level] = delta.rename(columns={"pickrate": "pick_change", "winrate": "win_change"})

    points = pd.concat(viewport_points)
    if points.empty:
        ranges = [[-1, 1], [-1, 1]]
    else:
        low, high = points.min(), points.max()
        half_span = max(1, (high - low).max() * 0.55)
        ranges = [[mid - half_span, mid + half_span] for mid in (high + low) / 2]

    figures = []
    for level, level_rows in changes.items():
        label = ASCENSION_STYLES.get(level, ASCENSION_STYLES[None])["label"]
        color = "#000000" if level in (0, 20) else "#4477AA"
        figure = go.Figure()
        if level_rows.empty:
            figure.add_annotation(text="No comparable cards in this patch pair.", showarrow=False,
                                  x=0.5, y=0.5, xref="paper", yref="paper")
        else:
            _add_distribution(figure, level_rows, pool)
        lengths = np.hypot(level_rows["pick_change"], level_rows["win_change"])
        largest = level_rows.loc[lengths.sort_index().nlargest(10).index]
        hover = (
            "<b>%{text}</b><br>Pick-rate change: %{x:+.2f} pp"
            "<br>Win-rate change: %{y:+.2f} pp<extra>" + label + "</extra>"
        )
        for rows, marker in (
            (level_rows.drop(largest.index), dict(color="grey", size=5, opacity=0.5)),
            (largest, dict(color=color, size=11, line=dict(width=1, color="white"))),
        ):
            if rows.empty:
                continue
            figure.add_trace(go.Scatter(
                x=rows["pick_change"], y=rows["win_change"], mode="markers",
                name=label, customdata=rows.index.tolist(), text=[escape(name) for name in rows.index],
                marker=marker, hovertemplate=hover, showlegend=False,
            ))

        for row in largest.itertuples():
            figure.add_annotation(
                x=row.pick_change, y=row.win_change, ax=0, ay=0,
                xref="x", yref="y", axref="x", ayref="y",
                showarrow=True, arrowhead=2, arrowsize=0.75, arrowwidth=1,
                opacity=0.38, arrowcolor=color,
            )
        if card in level_rows.index:
            selected = level_rows.loc[card]
            figure.add_trace(go.Scatter(
                x=[selected.pick_change], y=[selected.win_change], mode="markers+text",
                marker=dict(color="#FFD700", line=dict(width=2, color="DarkSlateGrey"),
                            size=20, symbol="star"),
                customdata=[card], text=[escape(card)], textposition="top right",
                showlegend=False, hovertemplate=hover,
            ))

        figure.update_layout(
            template="plotly_white", title=label, hoverdistance=6,
            margin=dict(l=55, r=65, t=48, b=55, autoexpand=False),
        )
        figure.update_xaxes(title="Change in pick rate", range=ranges[0], constrain="domain")
        figure.update_yaxes(title="Change in win rate among picks", range=ranges[1],
                            scaleanchor="x", scaleratio=1, constrain="domain")
        figure.add_vline(x=0, line=dict(color="#697782", width=1.5))
        figure.add_hline(y=0, line=dict(color="#697782", width=1.5))
        figures.append(figure)
    return figures


def _add_distribution(figure, rows, pool):
    # Double the original bin count on each axis to halve the cell dimensions.
    limit = max(1, rows.abs().max().max()) * 1.15
    bins = 4 * max(1, round(100 / (2 * limit / 12)))
    counts, edges, _ = np.histogram2d(
        rows["pick_change"], rows["win_change"], bins=bins, range=[(-100, 100)] * 2,
    )
    density = np.where(counts.T > 0, counts.T, None)
    figure.add_trace(go.Heatmap(
        x=edges, y=edges, z=density.tolist(), hoverongaps=False,
        colorscale=["rgba(0,0,0,0)"] * 2, showscale=False,
        hovertemplate="Pick-rate change: %{x:+.2f} pp<br>Win-rate change: %{y:+.2f} pp"
                      "<br>Cards: %{z}<extra></extra>",
    ))
    centers = (edges[:-1] + edges[1:]) / 2
    figure.add_trace(go.Contour(
        x=centers, y=centers, z=counts.T, ncontours=10,
        contours=dict(coloring="fill", showlines=False), hoverinfo="skip",
        colorscale=constants.colors_dict.get(pool, "Blues"), zmin=0,
        colorbar=dict(title=dict(text="Card density", side="right"), thickness=8, len=0.6),
    ))


def register_patch_vector_callbacks(app, provider):
    """Register the patch vector against the balance tab's shared controls."""

    @app.callback(
        Output("patch-vector", "children"),
        Output("vector-status", "children"),
        Input("balance-pool", "value"),
        Input("balance-group", "value"),
        Input("balance-range", "value"),
        Input("balance-floor", "value"),
        Input("balance-upgrade", "value"),
        Input("balance-card", "value"),
    )
    def update_patch_vector(pool, group, version_range, floor, upgrade, card):
        builds = constants.patches_for_group(group)
        if not version_range or len(version_range) < 2:
            figure = empty_chart("Select a range spanning two versions.")
            return _patch_vector_graph(figure), "Select a version range to compare."
        start, end = sorted(
            max(0, min(int(index), len(builds) - 1))
            for index in version_range[:2]
        )
        from_patch, to_patch = builds[start], builds[end]
        if from_patch == to_patch:
            figure = empty_chart("Choose two different patches.")
            return _patch_vector_graph(figure), "Select a version range spanning two different patches."

        tables = selected_tables(provider, pool, group, floor)
        figures = patch_vector_figures(tables, from_patch, to_patch, upgrade, card, pool)
        return [_patch_vector_graph(figure, i) for i, figure in enumerate(figures)], ""

    @app.callback(
        Output("balance-card", "value", allow_duplicate=True),
        Input({"type": "balance-scatter", "panel": ALL}, "clickData"),
        prevent_initial_call=True,
    )
    def inspect_clicked_card(clicks):
        trigger = ctx.triggered_id
        if not isinstance(trigger, dict) or trigger["panel"] >= len(clicks):
            return no_update
        points = (clicks[trigger["panel"]] or {}).get("points", [])
        name = points[0].get("customdata") if points else None
        return name if isinstance(name, str) else no_update
