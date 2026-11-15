"""Opponent-profile visualization for one selected picked card."""

import plotly.graph_objects as go

from sls_plotly.comparison import MIN_OBSERVATIONS


def create_opponent_profile_figure(
    comparison_data,
    selected_card,
    *,
    mode="preference",
    from_version=None,
    to_version=None,
):
    """Show one picked card against every sufficiently observed alternative."""
    if not selected_card or comparison_data.empty:
        return go.Figure()

    profile = comparison_data[
        (comparison_data["picked"] == selected_card)
        & (comparison_data["times_picked_then_offered"] >= MIN_OBSERVATIONS)
    ].copy()
    if profile.empty:
        return go.Figure()

    difference = mode == "difference"
    profile = profile.sort_values("pickrate")
    if difference:
        values = profile["pickrate"]
        base = 0
        customdata = profile[[
            "from_pickrate",
            "to_pickrate",
            "from_sample_size",
            "to_sample_size",
        ]].to_numpy()
        hover = (
            "Opponent: %{x}<br>"
            f"{from_version}: %{{customdata[0]:.1%}} (n=%{{customdata[2]:,}})<br>"
            f"{to_version}: %{{customdata[1]:.1%}} (n=%{{customdata[3]:,}})<br>"
            "Change: %{y:+.1f} PP<br><extra></extra>"
        )
        axis = dict(title="Preference change (PP)", zeroline=True)
        subtitle = f"change from {from_version} to {to_version}"
    else:
        values = profile["pickrate"] - 0.5
        base = 0.5
        customdata = profile[["pickrate", "times_picked_then_offered"]].to_numpy()
        hover = (
            "Opponent: %{x}<br>Preference: %{customdata[0]:.1%}<br>"
            "sample size: %{customdata[1]:,}<br><extra></extra>"
        )
        axis = dict(title="Preference for selected card", range=[0, 1], tickformat=".0%")
        subtitle = "preference against each alternative"

    figure = go.Figure(go.Bar(
        x=profile["not_picked"],
        y=values,
        base=base,
        width=0.45,
        customdata=customdata,
        hovertemplate=hover,
        showlegend=False,
    ))
    if not difference:
        figure.add_hline(y=0.5, line_dash="dash", line_color="#637282", line_width=1)

    figure.update_layout(
        title={
            "text": f"Opponent profile<br><sup>{selected_card} · {subtitle}</sup>",
            "x": 0.02,
            "xanchor": "left",
        },
        xaxis=dict(title="Not picked card", tickangle=-45, automargin=True),
        yaxis=axis,
        margin=dict(l=55, r=25, t=75, b=120),
        height=470,
        bargap=0.45,
    )
    return figure
