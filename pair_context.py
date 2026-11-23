"""Visualizations for contextualizing one selected card pair."""

from math import ceil, isnan

import plotly.graph_objects as go

from sls_plotly.comparison import MIN_OBSERVATIONS


CONTEXT_OPTIONS = [
    {"label": "Progression", "value": "progression"},
    {"label": "HP", "value": "hp"},
    {"label": "Ascension", "value": "ascension"},
]


def _floor_range(first_floor, last_floor):
    if last_floor is None or (isinstance(last_floor, float) and isnan(last_floor)):
        return f"{int(first_floor)}+"
    return f"{int(first_floor)}–{int(last_floor)}"


def _pair_title(title, picked_card, not_picked_card):
    return {
        "text": f"{title}<br><sup>{picked_card} over {not_picked_card}</sup>",
        "x": 0.02,
        "xanchor": "left",
    }


def _trim_hp_context(context):
    """Keep HP through 100, extending only to well-observed higher buckets."""
    high_hp_data = context[
        (context["last_hp"] > 100)
        & (context["sample_size"] >= MIN_OBSERVATIONS)
    ]
    max_hp = (
        max(100, int(high_hp_data["last_hp"].max()))
        if not high_hp_data.empty
        else 100
    )
    return context[context["last_hp"] <= max_hp].copy()


def progression_label(segment, first_floor, last_floor):
    act = 4 if int(segment) == 6 else int(segment) // 2 + 1
    return f"A{act} · {_floor_range(first_floor, last_floor)}"


def _context_axis(context, dimension):
    """Return plotting labels and axis metadata for one context dimension."""
    if dimension == "progression":
        labels = context.apply(
            lambda row: progression_label(
                row.segment, row.first_floor, row.last_floor
            ),
            axis=1,
        )
        return context, labels, "run progression", "Run progression", 1

    if dimension == "hp":
        context = _trim_hp_context(context)
        labels = context.apply(
            lambda row: f"{int(row.first_hp)}–{int(row.last_hp)}",
            axis=1,
        )
        bucket_size = int(context.iloc[0].last_hp - context.iloc[0].first_hp + 1)
        tick_step = max(1, ceil(len(labels) / 10))
        return (
            context,
            labels,
            "current HP",
            f"Current HP ({bucket_size}-HP buckets)",
            tick_step,
        )

    if dimension == "ascension":
        labels = context["ascension"].map(lambda value: f"A{int(value)}")
        return context, labels, "Ascension", "Ascension", 1

    raise ValueError(f"Unknown pair-context dimension: {dimension}")


def _preference_deviation_bar(
    context,
    labels,
    title,
    dimension_title,
    picked_card,
    not_picked_card,
    *,
    tick_step=1,
):
    """Show discrete pair preferences as deviations from the 50% indifference point."""
    enough_data = context["sample_size"] >= MIN_OBSERVATIONS
    preference = context["pickrate"].where(enough_data)

    figure = go.Figure(
        go.Bar(
            x=labels,
            y=preference - 0.5,
            base=0.5,
            customdata=list(zip(context["pickrate"], context["sample_size"])),
            marker_color=[
                "#BF7D2C" if p < 0.5 else "#056A62" for p in preference
            ],
            hovertemplate=(
                "Picked card: " + picked_card + "<br>"
                "Not picked card: " + not_picked_card + "<br>"
                "%{x}<br>"
                "Preference: %{customdata[0]:.1%}<br>"
                "sample size: %{customdata[1]:,}<br>"
                "<extra></extra>"
            ),
            showlegend=False,
        )
    )

    if (~enough_data).any():
        figure.add_trace(
            go.Scatter(
                x=labels[~enough_data],
                y=[0.5] * int((~enough_data).sum()),
                mode="markers",
                marker=dict(symbol="x", size=7, color="#637282"),
                customdata=context.loc[~enough_data, "sample_size"],
                hovertemplate=(
                    "%{x}<br>"
                    "No data<br>"
                    "sample size: %{customdata:,}<br>"
                    f"minimum required: {MIN_OBSERVATIONS}<br>"
                    "<extra></extra>"
                ),
                showlegend=False,
            )
        )

    figure.add_hline(y=0.5, line_dash="dash", line_color="#637282", line_width=1)
    tick_values = labels.iloc[::tick_step]
    figure.update_layout(
        title=_pair_title(title, picked_card, not_picked_card),
        margin=dict(l=55, r=20, t=75, b=60),
        xaxis=dict(
            title=dimension_title,
            tickmode="array",
            tickvals=tick_values,
            ticktext=tick_values,
        ),
        yaxis=dict(
            title="Preference for picked card",
            range=[0, 1],
            tickformat=".0%",
        ),
        bargap=0.28,
    )
    return figure


def create_pair_context_figure(context, dimension, picked_card, not_picked_card):
    """Create the requested contextual view for one selected card pair."""
    if context.empty:
        return go.Figure()

    context, labels, title_dimension, axis_title, tick_step = _context_axis(
        context, dimension
    )
    return _preference_deviation_bar(
        context,
        labels,
        f"Preference by {title_dimension}",
        axis_title,
        picked_card,
        not_picked_card,
        tick_step=tick_step,
    )


def create_pair_context_difference_figure(
    from_context,
    to_context,
    dimension,
    picked_card,
    not_picked_card,
    from_version,
    to_version,
):
    """Show one pair's before/after preference across a context dimension."""
    if from_context.empty or to_context.empty:
        return go.Figure()

    context_columns = [
        column
        for column in from_context.columns
        if column not in {"pickrate", "sample_size"}
    ]
    context = from_context.merge(
        to_context,
        on=context_columns,
        how="outer",
        suffixes=("_from", "_to"),
    ).rename(
        columns={
            "pickrate_from": "from_pickrate",
            "pickrate_to": "to_pickrate",
            "sample_size_from": "from_sample_size",
            "sample_size_to": "to_sample_size",
        }
    )
    context[["from_sample_size", "to_sample_size"]] = context[
        ["from_sample_size", "to_sample_size"]
    ].fillna(0)
    context["sample_size"] = context[
        ["from_sample_size", "to_sample_size"]
    ].min(axis=1)
    context, labels, title_dimension, axis_title, tick_step = _context_axis(
        context, dimension
    )

    enough_data = context["sample_size"] >= MIN_OBSERVATIONS
    change = (context["to_pickrate"] - context["from_pickrate"]) * 100
    customdata = list(
        zip(
            context["from_pickrate"],
            context["to_pickrate"],
            context["from_sample_size"],
            context["to_sample_size"],
            change,
        )
    )
    hover = (
        "%{x}<br>"
        f"{from_version}: %{{customdata[0]:.1%}} (n=%{{customdata[2]:,}})<br>"
        f"{to_version}: %{{customdata[1]:.1%}} (n=%{{customdata[3]:,}})<br>"
        "Change: %{customdata[4]:+.1f} PP<br><extra></extra>"
    )

    connector_x, connector_y = [], []
    for label, from_rate, to_rate in zip(
        labels[enough_data],
        context.loc[enough_data, "from_pickrate"],
        context.loc[enough_data, "to_pickrate"],
    ):
        connector_x.extend([label, label, None])
        connector_y.extend([from_rate, to_rate, None])

    figure = go.Figure(go.Scatter(
        x=connector_x,
        y=connector_y,
        mode="lines",
        line=dict(color="#b8bec7", width=2),
        hoverinfo="skip",
        showlegend=False,
    ))
    valid_customdata = [
        data for data, valid in zip(customdata, enough_data) if valid
    ]
    for column, version in (
        ("from_pickrate", from_version),
        ("to_pickrate", to_version),
    ):
        figure.add_trace(go.Scatter(
            x=labels[enough_data],
            y=context.loc[enough_data, column],
            mode="markers",
            name=version,
            customdata=valid_customdata,
            hovertemplate=hover,
        ))

    if (~enough_data).any():
        figure.add_trace(go.Scatter(
            x=labels[~enough_data],
            y=[0.5] * int((~enough_data).sum()),
            mode="markers",
            marker=dict(symbol="x", size=7, color="#637282"),
            customdata=list(zip(
                context.loc[~enough_data, "from_sample_size"],
                context.loc[~enough_data, "to_sample_size"],
            )),
            hovertemplate=(
                "%{x}<br>No comparable data<br>"
                f"{from_version}: n=%{{customdata[0]:,}}<br>"
                f"{to_version}: n=%{{customdata[1]:,}}<br>"
                f"minimum required: {MIN_OBSERVATIONS} per version<br>"
                "<extra></extra>"
            ),
            showlegend=False,
        ))

    figure.add_hline(y=0.5, line_dash="dash", line_color="#637282", line_width=1)
    tick_values = labels.iloc[::tick_step]
    figure.update_layout(
        title=_pair_title(
            f"Preference change by {title_dimension}",
            picked_card,
            not_picked_card,
        ),
        margin=dict(l=55, r=20, t=75, b=95),
        xaxis=dict(
            title=axis_title,
            tickmode="array",
            tickvals=tick_values,
            ticktext=tick_values,
        ),
        yaxis=dict(title="Preference for picked card", range=[0, 1], tickformat=".0%"),
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="left", x=0),
    )
    return figure
