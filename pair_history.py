"""Version history visualization for one selected card pair."""

import plotly.graph_objects as go

from sls_plotly.comparison import MIN_OBSERVATIONS


VERSION_HISTORY_NOTE = f"Versions with n < {MIN_OBSERVATIONS} are omitted"


def create_pair_version_history_figure(
    history,
    picked_card,
    not_picked_card,
    *,
    selected_version=None,
    from_version=None,
    to_version=None,
):
    """Show one pair's preference across the stored main game versions."""
    if history.empty:
        return go.Figure()

    history = history.copy()
    enough_data = history["sample_size"] >= MIN_OBSERVATIONS
    history["display_pickrate"] = history["pickrate"].where(enough_data)

    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=history["version"],
            y=history["display_pickrate"],
            mode="lines+markers",
            connectgaps=False,
            customdata=history["sample_size"],
            hovertemplate=(
                "%{x}<br>"
                "Preference: %{y:.1%}<br>"
                "sample size: %{customdata:,}<br>"
                "<extra></extra>"
            ),
            showlegend=False,
        )
    )

    highlighted = []
    for label, version in (("Selected", selected_version), ("From", from_version), ("To", to_version)):
        if not version or version == "all":
            continue
        matching = history[(history["version"] == version) & enough_data]
        if matching.empty:
            continue
        row = matching.iloc[0]
        highlighted.append((label, version, row["pickrate"], row["sample_size"]))

    for label, version, preference, sample_size in highlighted:
        figure.add_trace(
            go.Scatter(
                x=[version],
                y=[preference],
                mode="markers",
                marker=dict(size=11),
                name=label if len(highlighted) > 1 else version,
                customdata=[[sample_size]],
                hovertemplate=(
                    f"{version}<br>"
                    "Preference: %{y:.1%}<br>"
                    "sample size: %{customdata[0]:,}<br>"
                    "<extra></extra>"
                ),
                showlegend=len(highlighted) > 1,
            )
        )

    figure.add_hline(y=0.5, line_dash="dash", line_color="#637282", line_width=1)

    tick_step = max(1, (len(history) + 8) // 9)
    tick_values = history["version"].iloc[::tick_step]
    figure.update_layout(
        title={
            "text": (
                "Preference over versions"
                f"<br><sup>{picked_card} over {not_picked_card}</sup>"
            ),
            "x": 0.02,
            "xanchor": "left",
        },
        margin=dict(l=70, r=20, t=78, b=68),
        xaxis=dict(
            title="Game version",
            type="category",
            categoryorder="array",
            categoryarray=history["version"].tolist(),
            tickmode="array",
            tickvals=tick_values,
            ticktext=tick_values,
            tickangle=-45,
            automargin=True,
            title_standoff=12,
        ),
        yaxis=dict(
            title="Preference for picked card",
            range=[0, 1],
            tickformat=".0%",
            automargin=True,
            title_standoff=10,
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
    )
    return figure
