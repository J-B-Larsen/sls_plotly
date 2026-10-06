"""Plotly heatmap figure construction."""

import plotly.graph_objects as go


def create_heatmap(
    filtered,
    card_order_x,
    card_order_y,
    selected_card=None,
    hovered_card_x=None,
    hovered_card_y=None,
):
    """Build a card comparison heatmap figure."""
    figure = go.Figure(
        go.Heatmap(
            z=filtered["pickrate"],
            x=filtered["picked"],
            y=filtered["not_picked"],
            colorscale="BrBG",
            hovertemplate=(
                "X: %{x}<br>"
                "Y: %{y}<br>"
                "pickrate: %{z:.3f}<br>"
                "<extra></extra>"
            ),
        )
    )

    figure.update_xaxes(categoryorder="array", categoryarray=card_order_x)
    figure.update_yaxes(categoryorder="array", categoryarray=card_order_y)
    figure.update_layout(
        xaxis=dict(side="top", tickangle=-45, tickfont=dict(size=10)),
        yaxis=dict(autorange="reversed", tickfont=dict(size=10)),
        margin=dict(t=175, l=0, r=0, b=0),
        width=1000,
        height=1000,
    )

    if hovered_card_x in card_order_x:
        figure.update_xaxes(
            ticktext=[
                f"<b>{card}</b>" if card == hovered_card_x else card
                for card in card_order_x
            ],
            tickvals=card_order_x,
        )
        figure.update_yaxes(
            ticktext=[
                f"<b>{card}</b>" if card == hovered_card_y else card
                for card in card_order_y
            ],
            tickvals=card_order_y,
        )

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
