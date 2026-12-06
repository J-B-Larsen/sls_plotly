"""History of one card and measure, with separate Ascension series."""

from math import ceil, isfinite
from html import escape

import pandas as pd
import plotly.graph_objects as go

from sls_plotly.balance_patches import ASCENSION_STYLES, METRICS, build_date


def patch_history(card_tables, builds, metric, notes=None):

    figure = go.Figure()
    peaks = []
    has_values = False
    for level, card_data in card_tables.items():
        selected = card_data.reindex(builds)
        style = ASCENSION_STYLES[level]
        counts = selected[["total_offers", "total_picks", "picked_wins"]]
        detail = ("%{customdata[1]:,.0f} picks / %{customdata[0]:,.0f} offers" if metric == "pickrate"
                  else "%{customdata[2]:,.0f} picks in winning runs / %{customdata[1]:,.0f} picks")
        figure.add_trace(go.Scatter(
            name=style["label"], x=builds, y=selected[metric], customdata=counts,
            mode="lines+markers", connectgaps=False,
            line=dict(color=style["color"], dash=style["dash"], width=2.5),
            marker=dict(symbol=style["symbol"], size=6),
            hovertemplate="Version %{x}<br>" + style["label"] + " · %{y:.2f}%<br>" + detail + "<extra></extra>",
        ))
        peak = card_data[metric].max()
        if pd.notna(peak) and isfinite(peak):
            peaks.append(peak)
        has_values |= selected[metric].notna().any()

    # Keep the vertical scale stable when narrowing the game version range.
    top = min(100, max(10, 10 * ceil((max(peaks) + 2) / 10))) if peaks else 100
    ticks = sorted({0, len(builds) - 1}) if builds else []
    figure.update_xaxes(
        type="category", categoryorder="array", categoryarray=builds,
        range=[-0.3, len(builds) - 0.7], tickmode="array",
        tickvals=[builds[i] for i in ticks], tickangle=0, ticklabelstandoff=6,
        title="Game version (release order)", fixedrange=True, showgrid=False, automargin=True,
    )
    figure.update_yaxes(range=[0, top], title=METRICS[metric], fixedrange=True, ticksuffix="%", nticks=5,
                         gridcolor="#e4e8eb", zeroline=False, automargin=True)
    figure.update_layout(
        template="plotly_white", hovermode="closest", margin=dict(l=58, r=22, t=35, b=48),
        legend=dict(orientation="h", x=0, y=1.04, yanchor="bottom", itemclick=False, itemdoubleclick=False),
        font=dict(family="Segoe UI, Arial, sans-serif", size=12, color="#273746"),
    )
    markers = {}
    for note in notes or []:
        recorded = next((version for version in builds if build_date(version) >= note["date"]), None)
        if recorded:
            markers.setdefault(recorded, []).append(note)
    if markers:
        # A note's date is not a recorded game version. Put its marker on the first
        # available version on/after that date and state the mapping in the hover.
        figure.add_trace(go.Scatter(
            x=list(markers), y=[1] * len(markers), yaxis="y2", mode="markers",
            name="Patch note", marker=dict(symbol="triangle-down", size=10, color="#6e5f91"),
            customdata=[[", ".join(str(note["date"]) for note in grouped),
                         "<br>".join(f"{note['date']} · {escape(note['patch'])}" for note in grouped), recorded]
                        for recorded, grouped in markers.items()],
            hovertemplate=("Patch notes:<br>%{customdata[1]}"
                           "<br>First recorded version on/after: %{customdata[2]}<extra></extra>"),
        ))
        figure.update_layout(yaxis2=dict(overlaying="y", range=[0, 1.15], visible=False, fixedrange=True))
    if not has_values:
        figure.add_annotation(text="No recorded offers or picks for this measure and range.",
                              x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
    return figure
