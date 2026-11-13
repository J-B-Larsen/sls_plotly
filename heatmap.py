"""Plotly heatmap figure construction."""

import pandas as pd
import plotly.graph_objects as go


MIN_OBSERVATIONS = 50
MISSING_COLOR = "#b8bec7"
NOT_APPLICABLE_COLOR = "#ececec"


def create_heatmap(
    filtered,
    card_order_x,
    card_order_y,
    selected_card=None,

):
    """Build a card comparison heatmap figure."""
    pairs = pd.MultiIndex.from_product(
        [card_order_x, card_order_y], names=["picked", "not_picked"]
    ).to_frame(index=False)
    grid = pairs.merge(
        filtered[["picked", "not_picked", "times_picked_then_offered", "pickrate"]],
        on=["picked", "not_picked"],
        how="left",
    )
    grid["times_picked_then_offered"] = (
        grid["times_picked_then_offered"].fillna(0).astype(int)
    )

    sample_size = grid.pivot(
        index="not_picked", columns="picked", values="times_picked_then_offered"
    ).reindex(index=card_order_y, columns=card_order_x)
    pickrate = grid.pivot(
        index="not_picked", columns="picked", values="pickrate"
    ).reindex(index=card_order_y, columns=card_order_x)
    same_card = pd.DataFrame(
        sample_size.index.str.removesuffix("+1").to_numpy()[:, None]
        == sample_size.columns.str.removesuffix("+1").to_numpy(),
        index=card_order_y,
        columns=card_order_x,
    )
    no_data = ~same_card & (sample_size < MIN_OBSERVATIONS)
    displayed = ~same_card & (sample_size >= MIN_OBSERVATIONS)

    figure = go.Figure()
    figure.add_trace(
        go.Heatmap(
            z=no_data.astype(float).where(no_data),
            x=card_order_x,
            y=card_order_y,
            customdata=sample_size,
            colorscale=[[0, MISSING_COLOR], [1, MISSING_COLOR]],
            showscale=False,
            showlegend=True,
            hoverongaps=False,
            name=f"No data (<{MIN_OBSERVATIONS} observations)",
            hovertemplate=(
                "Picked card: %{x}<br>"
                "Not picked card: %{y}<br>"
                "No data<br>"
                "sample size: %{customdata:,}<br>"
                f"minimum required: {MIN_OBSERVATIONS}<br>"
                "<extra></extra>"
            ),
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
    figure.add_trace(
        go.Heatmap(
            z=pickrate.where(displayed),
            x=card_order_x,
            y=card_order_y,
            colorscale="BrBG",
            customdata=sample_size,
            hoverongaps=False,
            hovertemplate=(
                "Picked card: %{x}<br>"
                "Not picked card: %{y}<br>"
                "pickrate: %{z:.3f}<br>"
                "sample size: %{customdata:,}<br>"
                "<extra></extra>"
            ),
        )
    )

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
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.06,
            xanchor="left",
            x=0,
        ),
        margin=dict(t=175, l=20, r=20, b=55),
        autosize=True,
    )
    ### should be updated in the in the updata function to highlight the hovered card and selected card


    if selected_card:
        x_card = selected_card.get("x")
        y_card = selected_card.get("y")
        if x_card in card_order_x and y_card in card_order_y:
            figure.add_shape(
                type="rect",
                x0=card_order_x.index(x_card) - 0.5,
                x1=card_order_x.index(x_card) + 0.5,
                y0=card_order_y.index(y_card) - 0.5,
                y1=card_order_y.index(y_card) + 0.5,
                line=dict(color="red", width=3),
                fillcolor="rgba(0,0,0,0)",
            )

    return figure
