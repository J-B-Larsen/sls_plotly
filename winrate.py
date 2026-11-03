"""Plotly winrate figure construction."""

import plotly.express as px
import sls_plotly.constants as constants


def winrate(
    card_data,
    character1,
    card_select=None,
):
    """Build a card comparison winrate figure."""

    highlighted = card_data["color"].eq(character1)
    
    upgrade_cards = card_data["name"].str.endswith("+1")
    

    colors_dict = {
        "ironclad": "#EE6677",
        "silent": "#228833",
        "defect": "#66CCEE",
        "watcher": "#AA3377",
        "colorless": "#BBBBBB",
        "curse": "#000000",
}
    figure = px.scatter(
        card_data,
        x="winrate",
        y="pickrate",
        color="color",
        color_discrete_map=colors_dict,
        hover_data=["name", "rarity", "total_offers", "total_picks"],
        custom_data=[highlighted,upgrade_cards, "name", "rarity", "total_offers", "total_picks"],
        labels={"winrate": "Win Rate", "pickrate": "Pick Rate"},

    )

    
    for trace in figure.data:
        if trace.type != "scatter":
            continue

        if trace.customdata is None:
            continue

        trace_highlighted = [point[0] for point in trace.customdata]
        trace_upgrade = [point[1] for point in trace.customdata]
        trace_search = [point[2] for point in trace.customdata]

        trace.marker.size = [
            10.0 if highlighted else 7.0
            for highlighted in trace_highlighted
        ]

        trace.marker.symbol = [
            "triangle-up" if upgrade else "circle"
            for upgrade in trace_upgrade
        ]

        trace.marker.line.width = [
            3 if name == card_select else 0
            for name in trace_search
        ]

        trace.marker.line.color = [
            "black" if name == card_select else "rgba(0,0,0,0)"
            for name in trace_search
        ]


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
        autosize=True,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.15,
            xanchor="center",
            x=0.5,
        ),

                
    )    
    figure.update_yaxes(
        scaleanchor="x",
        scaleratio=1
    )
    return figure
