"""Card-weighted summaries of changes between recorded game versions."""

from math import ceil

import pandas as pd
import plotly.graph_objects as go

from sls_plotly.balance_patches import ASCENSION_STYLES, empty_chart

MIN_PICKS = 50
MIN_SUMMARY_CARDS = 5
COUNTS = ["total_offers", "total_picks", "picked_wins"]


def paired_changes(data, before, after, upgrade):
    """Pool counts first and retain absent endpoints as missing, not zero."""
    data = data.loc[data.card.str.endswith("+1").eq(bool(upgrade))]
    rates = data.groupby(["card", "patch"])[COUNTS].sum()
    rates["pickrate"] = 100 * rates.total_picks / rates.total_offers.where(rates.total_offers.gt(0))
    rates["winrate"] = 100 * rates.picked_wins / rates.total_picks.where(rates.total_picks.gt(0))
    rates = rates.reset_index()
    first = rates.loc[rates.patch.eq(before)].set_index("card").drop(columns="patch")
    last = rates.loc[rates.patch.eq(after)].set_index("card").drop(columns="patch")
    rows = first.add_suffix("_before").join(last.add_suffix("_after"), how="outer")
    rows = rows.loc[rows.total_offers_before.gt(0) | rows.total_offers_after.gt(0)].copy()
    rows["pick_change"] = rows.pickrate_after - rows.pickrate_before
    rows["win_change"] = rows.winrate_after - rows.winrate_before
    rows["comparable"] = rows[["pick_change", "win_change"]].notna().all(axis=1)
    rows["supported"] = rows.comparable & rows.total_picks_before.ge(MIN_PICKS) & rows.total_picks_after.ge(MIN_PICKS)
    return rows


def transition_summaries(data, versions, upgrade):
    """One observation per adjacent recorded-version pair, never bridge a gap.

    Cards are matched within each transition. The eligible set may change across
    transitions, so its size and exclusions travel with every overview mark.
    """
    records = []
    for before, after in zip(versions, versions[1:]):
        rows = paired_changes(data, before, after, upgrade)
        supported = rows.loc[rows.supported]
        n = len(supported)
        records.append({"before": before, "after": after, "n": n, "excluded": len(rows) - n,
                        "movement": float(supported.pick_change.abs().median()) if n >= MIN_SUMMARY_CARDS else None})
    return records


def version_overview(summaries, versions, before, after, context):
    """Show typical choice movement, with explicit adjacent-pair click targets."""
    if len(versions) < 2:
        return empty_chart("At least two recorded versions are needed.")
    figure = go.Figure()
    peaks = []
    for level, records in summaries.items():
        style = ASCENSION_STYLES[level]
        details = [[row["before"], row["after"], row["n"], row["excluded"], context] for row in records]
        values = [row["movement"] for row in records]
        peaks.extend(value for value in values if value is not None)
        figure.add_trace(go.Scatter(
            x=list(range(len(records))), y=values, mode="lines+markers", connectgaps=False,
            name=style["label"], customdata=details,
            line=dict(color=style["color"], dash=style["dash"], width=2),
            marker=dict(symbol=style["symbol"], size=7),
            hovertemplate=(style["label"] + "<br>%{customdata[0]} → %{customdata[1]}"
                           "<br>Median absolute pick-rate change: %{y:.2f} pp"
                           "<br>%{customdata[2]} matched cards · %{customdata[3]} excluded"
                           "<br>50+ picks at both endpoints · click to compare<extra></extra>"),
        ))
        # A cross on a separate bottom rail is unavailable, not zero movement.
        missing = [i for i, row in enumerate(records) if row["movement"] is None]
        if missing:
            figure.add_trace(go.Scatter(
                x=missing, y=[.03 if level != 20 else .10] * len(missing), yaxis="y2", mode="markers",
                name="Insufficient cards", showlegend=False,
                marker=dict(symbol="x", color=style["color"], size=7),
                customdata=[details[i] for i in missing],
                hovertemplate=(style["label"] + "<br>%{customdata[0]} → %{customdata[1]}"
                               "<br>Summary unavailable: %{customdata[2]} eligible cards"
                               "<br>At least 5 needed · click to inspect<extra></extra>"),
            ))
    adjacent = list(zip(versions, versions[1:]))
    selected = (before, after) in adjacent
    if selected:
        i = adjacent.index((before, after))
        figure.add_vrect(x0=i - .3, x1=i + .3, fillcolor="#75899d", opacity=.13, line_width=0, layer="below")
    elif before in versions and after in versions and versions.index(before) < versions.index(after):
        # Outline the spanned transitions without implying their values add up.
        left, right = versions.index(before), versions.index(after) - 1
        figure.add_vrect(x0=left - .3, x1=right + .3, fillcolor="rgba(0,0,0,0)",
                         line=dict(color="#75899d", width=1, dash="dot"), layer="below")
    n = len(adjacent)
    step = max(1, ceil((n - 1) / 4))
    ticks = sorted(set(range(0, n, step)) | {n - 1})
    figure.update_xaxes(range=[-.5, n - .5], tickmode="array", tickvals=ticks,
                        ticktext=[versions[i + 1] for i in ticks], tickangle=0, fixedrange=True,
                        title=dict(text="After version · release order", standoff=5), showgrid=False)
    top = max(1, ceil(max(peaks, default=0) * 1.15))
    figure.update_yaxes(range=[0, top], fixedrange=True, title="Typical change (pp)", nticks=4,
                        gridcolor="#edf1f4", zeroline=False)
    figure.update_layout(
        template="plotly_white", margin=dict(l=58, r=16, t=30, b=42),
        font=dict(family="Segoe UI, Arial, sans-serif", size=11, color="#34485a"),
        legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", itemclick=False, itemdoubleclick=False),
        yaxis2=dict(overlaying="y", range=[0, 1], visible=False, fixedrange=True),
        hovermode="closest", clickmode="event", dragmode=False,
    )
    if not peaks:
        figure.add_annotation(text="No transition has 5 eligible cards.", x=.5, y=.55,
                              xref="paper", yref="paper", showarrow=False)
    return figure
