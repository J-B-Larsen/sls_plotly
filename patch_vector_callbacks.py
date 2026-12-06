"""Comparable, selectable card changes between recorded game versions."""

from functools import lru_cache
from html import escape
from math import ceil, floor

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from dash import Input, Output

from sls_plotly import constants
from sls_plotly.balance_patches import empty_chart
from sls_plotly.balance_distributions import (
    MIN_SUMMARY_CARDS, paired_changes,
    transition_summaries, version_overview,
)

SELECTED_COLOR = "#FFD700"


def shared_ranges(pairs, include_sparse=False):
    """Fit both panels together, retain every point and include the zero origin."""
    ranges = {}
    for axis, column in (("x", "pick_change"), ("y", "win_change")):
        values = [rows.loc[rows.comparable if include_sparse else rows.supported, column]
                  for rows in pairs.values()]
        series = pd.concat(values) if values else pd.Series(dtype=float)
        low = min(0, float(series.min())) if not series.empty else 0
        high = max(0, float(series.max())) if not series.empty else 0
        padding = max(1, (high - low) * .10)
        ranges[axis] = [floor(low - padding), ceil(high + padding)]
    return ranges


def density_settings(pairs):
    """Common bins and colour limits, independent of selection and sparse points."""
    # Keep the original square 12x12 count grid independent of how the display
    # axes fit the available screen. Resizing must not change the distribution.
    extents = [rows.loc[rows.supported, ["pick_change", "win_change"]].abs().max().max()
               for rows in pairs.values()]
    maximum = max([0] + [float(value) for value in extents if pd.notna(value)])
    limit = max(1, ceil(maximum * 1.12))
    edges = np.linspace(-limit, limit, 13)
    peaks = []
    for rows in pairs.values():
        eligible = rows.loc[rows.supported]
        counts, _, _ = np.histogram2d(eligible.pick_change, eligible.win_change, bins=(edges, edges))
        peaks.append(int(counts.max()))
    return {"start": float(edges[0]), "end": float(edges[-1]), "size": float(edges[1] - edges[0]),
            "maximum": max([1] + peaks)}


def change_figure(rows, ranges, selected=None, include_sparse=False, pool="THE_SILENT", density=None):
    """Refine the original density contours, largest-change vectors and selected star."""
    shown = rows.loc[rows.comparable if include_sparse else rows.supported]
    eligible = rows.loc[rows.supported]
    figure = go.Figure()
    density = density or density_settings({0: rows})
    if len(eligible) >= MIN_SUMMARY_CARDS:
        bins = {key: density[key] for key in ("start", "end", "size")}
        scale = list(constants.colors_dict.get(pool, constants.colors_dict["THE_SILENT"]))
        scale[0] = "rgba(255,255,255,0)"
        figure.add_trace(go.Histogram2dContour(
            x=eligible.pick_change.tolist(), y=eligible.win_change.tolist(),
            xbins=bins, ybins=bins, autobinx=False, autobiny=False,
            autocontour=False,
            contours=dict(start=0, end=density["maximum"], size=max(1, density["maximum"] / 8),
                          coloring="fill", showlines=False),
            colorscale=scale, zmin=0, zmax=density["maximum"], zauto=False,
            colorbar=dict(title=dict(text="Cards / bin", side="top", font=dict(size=13)), thickness=14,
                          x=1.015, xpad=4, len=.85, nticks=4, tickformat="d", tickfont=dict(size=12)),
            name="Card change distribution", showscale=True, showlegend=False,
            hovertemplate=("Pick-rate change: %{x:+.2f} pp"
                           "<br>Winning-pick-rate change: %{y:+.2f} pp"
                           "<br>Cards in this 2D bin: %{z:.0f}<extra></extra>"),
        ))
    hover = (
        "<b>%{text}</b><br>Pick-rate change: %{x:+.2f} pp"
        "<br>Winning-pick-rate change: %{y:+.2f} pp"
        "<br><br>Before: %{customdata[1]:,.0f} picks / %{customdata[2]:,.0f} offers"
        "<br>%{customdata[3]:,.0f} picks in winning runs"
        "<br>After: %{customdata[4]:,.0f} picks / %{customdata[5]:,.0f} offers"
        "<br>%{customdata[6]:,.0f} picks in winning runs"
        "<br>%{customdata[7]}<extra></extra>"
    )
    def custom_data(subset, label):
        return [[name, row.total_picks_before, row.total_offers_before, row.picked_wins_before,
                 row.total_picks_after, row.total_offers_after, row.picked_wins_after, label]
                for name, row in subset.iterrows()]
    for supported, label in ((True, "50+ picks in each version"), (False, "Fewer than 50 picks")):
        subset = shown.loc[shown.supported.eq(supported)]
        if subset.empty:
            continue
        figure.add_trace(go.Scatter(
            x=subset.pick_change.tolist(), y=subset.win_change.tolist(), mode="markers",
            text=[escape(name.removesuffix("+1")) for name in subset.index], customdata=custom_data(subset, label),
            marker=dict(size=6, color="#627b8c" if supported else "#8995a0",
                        symbol="circle" if supported else "circle-open", opacity=0.4,
                        line=dict(width=1, color="white" if supported else "#8995a0")),
            name=label, showlegend=False, hovertemplate=hover,
        ))
    largest = eligible.assign(length=eligible.pick_change.pow(2) + eligible.win_change.pow(2)).nlargest(10, "length")
    if not largest.empty:
        figure.add_trace(go.Scatter(
            x=largest.pick_change.tolist(), y=largest.win_change.tolist(), mode="markers",
            text=[escape(name.removesuffix("+1")) for name in largest.index],
            customdata=custom_data(largest, "One of the ten largest changes"),
            marker=dict(size=10, color="#25343c", line=dict(color="white", width=1)),
            name="Ten largest changes", showlegend=False, hovertemplate=hover,
        ))
        for row in largest.itertuples():
            if row.pick_change == 0 and row.win_change == 0:
                continue
            figure.add_annotation(x=row.pick_change, y=row.win_change, ax=0, ay=0,
                                  xref="x", yref="y", axref="x", ayref="y",
                                  showarrow=True, arrowhead=2, arrowsize=.75,
                                  arrowwidth=1, arrowcolor="#25343c", opacity=.35)
    if len(eligible) < MIN_SUMMARY_CARDS and not shown.empty:
        figure.add_annotation(text="Density unavailable: fewer than 5 cards<br>with 50+ picks at both endpoints.",
                              x=.5, y=.99, xref="paper", yref="paper", showarrow=False,
                              font=dict(size=11, color="#596c7a"))
    if selected in shown.index:
        row = shown.loc[selected]
        label = "Selected card" if row.supported else "Selected card · fewer than 50 picks"
        figure.add_trace(go.Scatter(
            x=[row.pick_change], y=[row.win_change], mode="markers",
            text=[escape(selected.removesuffix("+1"))], customdata=custom_data(shown.loc[[selected]], label),
            marker=dict(size=18, color=SELECTED_COLOR, symbol="star" if row.supported else "star-open",
                        line=dict(color="#344d50", width=2)),
            name="Selected card", showlegend=False, hovertemplate=hover,
            zorder=2,
        ))
    if shown.empty:
        message = "No cards with 50+ picks in both versions." if rows.comparable.any() else "No comparable cards in these versions."
        figure.add_annotation(text=message, x=.5, y=.92, xref="paper", yref="paper",
                              showarrow=False, font=dict(color="#526273", size=13))
    figure.update_layout(
        # Reserve the same legend space in both panels before aspect constraints
        # run. Automatic margin growth otherwise gives them different scales.
        template="plotly_white", margin=dict(l=72, r=85, t=12, b=54, autoexpand=False),
        font=dict(family="Segoe UI, Arial, sans-serif", size=13, color="#34485a"),
        hoverlabel=dict(bgcolor="white", font_size=13), clickmode="event", dragmode=False,
    )
    figure.update_xaxes(title=dict(text="Pick-rate change (pp)", font=dict(size=14), standoff=10),
                        range=ranges["x"], fixedrange=True, constrain="range",
                        gridcolor="#edf1f4", zeroline=True, zerolinecolor="#8292a0", zerolinewidth=1.5)
    figure.update_yaxes(title=dict(text="Winning-pick-rate change (pp)", font=dict(size=14), standoff=10),
                        range=ranges["y"], fixedrange=True, scaleanchor="x", scaleratio=1, constrain="range",
                        gridcolor="#edf1f4", zeroline=True, zerolinecolor="#8292a0", zerolinewidth=1.5)
    return figure


def coverage_label(rows, include_sparse):
    count = int((rows.comparable if include_sparse else rows.supported).sum())
    sparse = int((rows.comparable & ~rows.supported).sum())
    absent = int((~rows.comparable).sum())
    pieces = [f"{count} cards shown"]
    if sparse:
        pieces.append(f"{sparse} sparse {'included' if include_sparse else 'hidden'}")
    if absent:
        pieces.append(f"{absent} without comparable data")
    return " · ".join(pieces)


def register_patch_vector_callbacks(app, provider):
    @lru_cache(maxsize=64)
    def data_for(pool, group, level, floor):
        return provider.get_comparison_per_patch(pool, group, level, floor)

    @lru_cache(maxsize=24)
    def timeline_for(pool, group, ascension, floor, upgrade):
        levels = (0, 20) if ascension == "compare" else (ascension,)
        if not provider.has_patch_context:
            levels = (None,)
        floor = None if floor == "all" or not provider.has_patch_context else floor
        # Coverage belongs to the pool/release group, not to the selected floor.
        # An empty floor must produce missing transitions rather than bridge them.
        pooled = data_for(pool, group, None, None)
        present = set(pooled.loc[pooled.total_offers.gt(0), "patch"])
        versions = [v for v in constants.patches_for_group(group) if v in present]
        summaries = {level: transition_summaries(data_for(pool, group, level, floor), versions, upgrade)
                     for level in levels}
        return versions, summaries

    @app.callback(
        Output("balance-version-overview", "figure"), Output("balance-version-status", "children"),
        Input("balance-pool", "value"), Input("balance-group", "value"),
        Input("balance-ascension", "value"), Input("balance-floor", "value"),
        Input("balance-upgrade", "value"), Input("balance-before", "value"), Input("balance-after", "value"),
    )
    def update_overview(pool, group, ascension, floor, upgrade, before, after):
        versions, summaries = timeline_for(pool, group, ascension, floor, upgrade)
        context = [pool, group, ascension, floor, upgrade]
        if len(versions) < 2:
            status = "Choose a release group with at least two recorded versions."
        elif (before, after) in list(zip(versions, versions[1:])):
            status = "Each point compares adjacent versions · selected pair shaded"
        else:
            status = "Each point compares adjacent versions · outline spans selected range"
        if any(row["movement"] is None for rows in summaries.values() for row in rows):
            status += " · × = fewer than 5 eligible cards"
        return version_overview(summaries, versions, before, after, context), status

    @app.callback(
        Output("balance-change-0", "figure"), Output("balance-change-20", "figure"),
        Output("balance-coverage-0", "children"), Output("balance-coverage-20", "children"),
        Output("balance-panel-0", "style"), Output("balance-panel-20", "style"),
        Output("balance-heading-0", "children"),
        Input("balance-pool", "value"), Input("balance-group", "value"),
        Input("balance-before", "value"), Input("balance-after", "value"),
        Input("balance-ascension", "value"), Input("balance-floor", "value"),
        Input("balance-upgrade", "value"), Input("balance-card", "value"),
        Input("balance-sparse", "value"),
    )
    def update(pool, group, before, after, ascension, floor, upgrade, card, sparse):
        levels = (0, 20) if ascension == "compare" else (ascension,)
        if not provider.has_patch_context:
            levels = (None,)
        style0 = {} if 0 in levels or None in levels else {"display": "none"}
        style20 = {} if 20 in levels else {"display": "none"}
        heading = "Ascension 0" if provider.has_patch_context else "Ascensions 0 + 20 pooled"
        versions = constants.patches_for_group(group)
        if before not in versions or after not in versions or versions.index(before) >= versions.index(after):
            blank = empty_chart("Choose a Before version earlier than After.")
            return blank, blank, "", "", style0, style20, heading
        pairs = {level: paired_changes(data_for(pool, group, level,
                    None if floor == "all" or not provider.has_patch_context else floor), before, after, upgrade)
                 for level in levels}
        include_sparse = "include" in (sparse or [])
        ranges = shared_ranges(pairs, include_sparse)
        density = density_settings(pairs)
        form = (card or "") + ("+1" if upgrade else "")
        figures, captions = {}, {}
        for level, rows in pairs.items():
            slot = 0 if level is None else level
            figures[slot] = change_figure(rows, ranges, form, include_sparse, pool, density)
            captions[slot] = coverage_label(rows, include_sparse)
        blank = empty_chart("Select a difficulty.")
        return (figures.get(0, blank), figures.get(20, blank), captions.get(0, ""), captions.get(20, ""),
                style0, style20, heading)
