"""Plotly heatmap figure construction."""

import plotly.graph_objects as go


def create_heatmap(
    filtered,
    card_order_x,
    card_order_y,
    selected_card=None,

):
    """Build a card comparison heatmap figure."""
    figure = go.Figure(
        go.Heatmap(
            z=filtered["pickrate"],
            x=filtered["picked"],
            y=filtered["not_picked"],
            colorscale="BrBG",
            customdata=filtered["times_picked_then_offered"],
            hovertemplate=(
                "X: %{x}<br>"
                "Y: %{y}<br>"
                "pickrate: %{z:.3f}<br>"
                "sample size: %{customdata:,}<br>"
                "<extra></extra>"
            ),
            
        )
    )

    figure.update_xaxes(
        categoryorder="array",
        categoryarray=card_order_x,
        automargin=True,
    )
    figure.update_yaxes(
        categoryorder="array",
        categoryarray=card_order_y,
        scaleanchor="x",
        scaleratio=1,
        automargin=True,
    )
    figure.update_layout(
        title="Card comparison heatmap",
        xaxis=dict(side="top", tickangle=-45, tickfont=dict(size=10), automargin=True),
        yaxis=dict(autorange="reversed", tickfont=dict(size=10), automargin=True),
        margin=dict(t=175, l=20, r=20, b=20),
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
