"""Plotly heatmap figure construction."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from sls_plotly.comparison import MIN_OBSERVATIONS

MISSING_COLOR = "#b8bec7"
NOT_APPLICABLE_COLOR = "#ececec"
SELECTABLE_TRACE_INDEX = 2


def _complete_grid(comparison_data, card_order_x, card_order_y, difference):
    """Return one row for every visible picked/not-picked card pair."""
    pairs = pd.MultiIndex.from_product(
        [card_order_x, card_order_y], names=["picked", "not_picked"]
    ).to_frame(index=False)
    columns = ["picked", "not_picked", "times_picked_then_offered", "pickrate"]
    if difference:
        columns += [
            "from_pickrate",
            "to_pickrate",
            "from_sample_size",
            "to_sample_size",
        ]

    grid = pairs.merge(
        comparison_data[columns], on=["picked", "not_picked"], how="left"
    )
    grid["times_picked_then_offered"] = (
        grid["times_picked_then_offered"].fillna(0).astype(int)
    )
    return grid


def _matrix(grid, column, card_order_x, card_order_y, fill_value=None):
    """Pivot one grid column into the displayed Y-by-X heatmap matrix."""
    matrix = grid.pivot(index="not_picked", columns="picked", values=column).reindex(
        index=card_order_y, columns=card_order_x
    )
    return matrix.fillna(fill_value) if fill_value is not None else matrix


def add_rarity_lines(figure, card_order, card_database):
    """Draw separators between Common, Uncommon, and Rare cards."""
    rarity_by_card = card_database.set_index("name")["rarity"]
    common_count = sum(rarity_by_card.get(card) == "Common" for card in card_order)
    uncommon_count = sum(rarity_by_card.get(card) == "Uncommon" for card in card_order)

    for boundary in (common_count - 0.5, common_count + uncommon_count - 0.5):
        figure.add_shape(
            type="line",
            x0=boundary,
            x1=boundary,
            y0=0,
            y1=1,
            xref="x",
            yref="paper",
            line=dict(color="black", width=2, dash="dash"),
        )
        figure.add_shape(
            type="line",
            x0=0,
            x1=1,
            y0=boundary,
            y1=boundary,
            xref="paper",
            yref="y",
            line=dict(color="black", width=2, dash="dash"),
        )


def _configure_heatmap_layout(figure, card_order_x, card_order_y):
    """Set axis labels, preserve square cells, and position the legend."""
    figure.update_xaxes(
        categoryorder="array",
        categoryarray=card_order_x,
        title_text="Picked card",
        constrain="domain",
        automargin=True,
    )
    figure.update_yaxes(
        categoryorder="array",
        categoryarray=card_order_y,
        title_text="Not picked card",
        scaleanchor="x",
        scaleratio=1,
        constrain="domain",
        automargin=True,
    )
    figure.update_layout(
        title="Card comparison heatmap",
        xaxis=dict(side="top", tickangle=-45, tickfont=dict(size=10), automargin=True),
        yaxis=dict(autorange="reversed", tickfont=dict(size=10), automargin=True),
        legend=dict(orientation="h", yanchor="top", y=-0.06, xanchor="left", x=0),
        margin=dict(t=175, l=20, r=20, b=55),
        autosize=True,
    )


def _outline_selected_cell(figure, selected_cell, card_order_x, card_order_y):
    """Outline the selected comparison when it is visible in both axes."""
    if not selected_cell:
        return

    x_card = selected_cell.get("x")
    y_card = selected_cell.get("y")
    if x_card not in card_order_x or y_card not in card_order_y:
        return

    x_index = card_order_x.index(x_card)
    y_index = card_order_y.index(y_card)
    figure.add_shape(
        type="rect",
        x0=x_index - 0.5,
        x1=x_index + 0.5,
        y0=y_index - 0.5,
        y1=y_index + 0.5,
        line=dict(color="black", width=3 ),
        fillcolor="rgba(0,0,0,0)",
    )


def create_heatmap(
    comparison_data,
    card_order_x,
    card_order_y,
    selected_cell=None,
    mode="preference",
    from_version=None,
    to_version=None,
):
    """Build a card comparison heatmap figure."""
    difference = mode == "difference"
    grid = _complete_grid(comparison_data, card_order_x, card_order_y, difference)

    sample_size = _matrix(
        grid,
        "times_picked_then_offered",
        card_order_x,
        card_order_y,
        fill_value=0,
    )
    pickrate = _matrix(grid, "pickrate", card_order_x, card_order_y)

    base_x = np.array([card.removesuffix("+1") for card in card_order_x])
    base_y = np.array([card.removesuffix("+1") for card in card_order_y])
    same_card = pd.DataFrame(
        base_y[:, None] == base_x,
        index=card_order_y,
        columns=card_order_x,
    )
    no_data = ~same_card & (sample_size < MIN_OBSERVATIONS)
    displayed = ~same_card & ~no_data

    figure = go.Figure()
    if difference:
        from_sample = _matrix(
            grid, "from_sample_size", card_order_x, card_order_y, fill_value=0
        )
        to_sample = _matrix(
            grid, "to_sample_size", card_order_x, card_order_y, fill_value=0
        )
        missing_customdata = np.dstack((from_sample, to_sample))
        missing_name = f"No data (<{MIN_OBSERVATIONS} per version)"
        missing_hover = (
            "Picked card: %{x}<br>"
            "Not picked card: %{y}<br>"
            "No data for comparison<br>"
            f"{from_version}: %{{customdata[0]:,}} observations<br>"
            f"{to_version}: %{{customdata[1]:,}} observations<br>"
            f"minimum required: {MIN_OBSERVATIONS} per version<br>"
            "<extra></extra>"
        )
    else:
        missing_customdata = sample_size
        missing_name = f"No data (<{MIN_OBSERVATIONS} observations)"
        missing_hover = (
            "Picked card: %{x}<br>"
            "Not picked card: %{y}<br>"
            "No data<br>"
            "sample size: %{customdata:,}<br>"
            f"minimum required: {MIN_OBSERVATIONS}<br>"
            "<extra></extra>"
        )

    figure.add_trace(
        go.Heatmap(
            z=no_data.astype(float).where(no_data),
            x=card_order_x,
            y=card_order_y,
            customdata=missing_customdata,
            colorscale=[[0, MISSING_COLOR], [1, MISSING_COLOR]],
            showscale=False,
            showlegend=True,
            hoverongaps=False,
            name=missing_name,
            hovertemplate=missing_hover,
        )
    )
    figure.add_trace(
        go.Heatmap(
            z=same_card.astype(float).where(same_card),
            x=card_order_x,
            y=card_order_y,
            colorscale=[[0, NOT_APPLICABLE_COLOR], [1, NOT_APPLICABLE_COLOR]],
            showscale=False,
            showlegend=True,
            hoverongaps=False,
            name="Not applicable (same card)",
            hovertemplate=(
                "Picked card: %{x}<br>"
                "Not picked card: %{y}<br>"
                "Not applicable (same card)<br>"
                "<extra></extra>"
            ),
        )
    )

    if difference:
        from_pickrate = _matrix(
            grid, "from_pickrate", card_order_x, card_order_y
        )
        to_pickrate = _matrix(grid, "to_pickrate", card_order_x, card_order_y)
        visible_values = pickrate.where(displayed).to_numpy()
        finite_values = visible_values[np.isfinite(visible_values)]
        color_limit = max(
            float(np.max(np.abs(finite_values))) if finite_values.size else 0.0,
            1.0,
        )
        trace_options = dict(
            colorscale="RdBu",
            zmin=-color_limit,
            zmax=color_limit,
            zmid=0,
            colorbar=dict(title="Preference change (PP)"),
            customdata=np.dstack(
                (from_pickrate, to_pickrate, from_sample, to_sample)
            ),
            hovertemplate=(
                "Picked card: %{x}<br>"
                "Not picked card: %{y}<br>"
                f"{from_version}: %{{customdata[0]:.1%}} "
                "(n=%{customdata[2]:,})<br>"
                f"{to_version}: %{{customdata[1]:.1%}} "
                "(n=%{customdata[3]:,})<br>"
                "Change: %{z:+.1f} PP<br>"
                "<extra></extra>"
            ),
        )
    else:
        trace_options = dict(
            colorscale="BrBG",
            customdata=sample_size,
            hovertemplate=(
                "Picked card: %{x}<br>"
                "Not picked card: %{y}<br>"
                "pickrate: %{z:.3f}<br>"
                "sample size: %{customdata:,}<br>"
                "<extra></extra>"
            ),
        )

    figure.add_trace(
        go.Heatmap(
            z=pickrate.where(displayed),
            x=card_order_x,
            y=card_order_y,
            hoverongaps=False,
            **trace_options,
        )
    )

    _configure_heatmap_layout(figure, card_order_x, card_order_y)
    _outline_selected_cell(figure, selected_cell, card_order_x, card_order_y)
    return figure
