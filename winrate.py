"""Plotly winrate figure construction."""

import plotly.express as px


def winrate(
    card_data,
    character1,
    card_select=None,
):
    """Build a card comparison winrate figure."""

    highlighted = card_data["color"].eq(character1)
    
    
    figure = px.scatter(
        card_data,
        x="winrate",
        y="pickrate",
        color="color",
        custom_data=[highlighted, "name", "rarity", "total_offers", "total_picks"],
        hover_data=["name", "rarity", "total_offers", "total_picks"],
        labels={"winrate": "Win Rate", "pickrate": "Pick Rate"},
        width=500,
        height=500,
        range_x=[0, 1],
        range_y=[0, 1],

    )
    
    for trace in figure.data:
        trace_highlighted = [point[0] for point in trace.customdata]
        trace.marker.opacity = [1.0 if highlighted else 0.5 for highlighted in trace_highlighted]
        trace_search = [point[1] for point in trace.customdata]
        trace.marker.size = [15 if name == card_select else 10 for name in trace_search]
        trace.marker.line.width = [3 if name == card_select else 0 for name in trace_search]
        trace.marker.line.color = ["black" if name == card_select else "rgba(0,0,0,0)" for name in trace_search]
        trace.marker.symbol = ["star" if name == card_select else "circle" for name in trace_search]


    if card_select:
        figure.update_layout(
            annotations=[
                    dict(
                        x=card_data.loc[card_data["name"] == card_select, "winrate"].values[0],
                        y=card_data.loc[card_data["name"] == card_select, "pickrate"].values[0],
                        xref="x",
                        yref="y",
                        text=card_select,
                        showarrow=True,
                        arrowhead=2,
                        ax=20,
                        ay=-20,
                    )
                ]
            )
    
    figure.update_layout(
        title="Card Winrate vs Pick Rate",
        xaxis_title="Win Rate",
        yaxis_title="Pick Rate",
        legend_title="Card Color",
       
                
    )

    return figure
