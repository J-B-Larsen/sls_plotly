"""Plotly heatmap figure construction."""

import plotly.graph_objects as go



def timeseries(
    filtered,
    selected_card=None,

):
    """Build a card comparison time series figure."""
    
    
    cardpair1 = filtered[selected_card["x"] == filtered["picked"]]
    cardpair2 = cardpair1[selected_card["y"] == cardpair1["not_picked"]]
    
    
    cardpair2.melt(
        id_vars=["picked", "not_picked"],
        value_vars=[f"count_{i}" for i in range(10)],
        var_name="time_block",
        value_name="time_count",
    )
    print("Melted data:", cardpair2)    
    
    figure = go.Figure(
        go.line(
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



    return figure
