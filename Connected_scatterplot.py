"""History of one card and measure, with separate Ascension series."""

from math import ceil, floor, isfinite

import plotly.graph_objects as go

from sls_plotly.balance_patches import ASCENSION_STYLES, METRICS


def patch_history(card_tables, builds, metric):

    figure = go.Figure()
    rates = []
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
            hovertemplate=style["label"] + " · %{y:.2f}%<br>" + detail + "<extra></extra>",
        ))
        rates.extend(value for value in selected[metric].dropna() if isfinite(value))

    bottom, top = 0, 100
    if rates:
        bottom = 10 * floor(min(rates) / 10)
        top = 10 * ceil(max(rates) / 10)
        if bottom == top:
            bottom, top = max(0, bottom - 10), min(100, top + 10)
    ticks = sorted({0, len(builds) - 1})
    figure.update_xaxes(
        type="category", categoryorder="array", categoryarray=builds,
        range=[-0.3, len(builds) - 0.7], tickmode="array",
        tickvals=[builds[i] for i in ticks], tickangle=0, ticklabelstandoff=6,
        title="Game version (release order)", fixedrange=False, showgrid=False, automargin=True,
    )
    figure.update_yaxes(range=[bottom, top], title=METRICS[metric], fixedrange=True, ticksuffix="%", dtick=10,
                         gridcolor="#e4e8eb", zeroline=False, automargin=True)
    figure.update_layout(
        template="plotly_white", dragmode="zoom", hovermode="x unified", margin=dict(l=60, r=30, t=45, b=52),
        legend=dict(orientation="h", x=0, y=1.04, yanchor="bottom", itemclick=False, itemdoubleclick=False),
        font=dict(family="Segoe UI, Arial, sans-serif", size=12, color="#273746"),
    )
    if not rates:
        figure.add_annotation(text="No recorded offers or picks for this measure and range.",
                              x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
    return figure
