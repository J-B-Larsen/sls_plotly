import plotly.graph_objects as go
import numpy as np
import plotly.express as px
import sls_plotly.constants as constants


def create_connected_scatterplot(mock_data, patch_range=(1, 10), card_select=None):
    


    
    filtered_data = mock_data[
        mock_data["patch"].between(constants.build_versions[patch_range[0]], constants.build_versions[patch_range[1]])
    ]

    fig = px.line(
        filtered_data,
        x="pickrate",
        y="winrate",
        color="card",
        line_group="card",
        markers=True,
        range_x=[0, 100],
        range_y=[0, 100],
   
    
    )

    last_point = constants.build_versions[patch_range[1]]

    fig.add_trace(go.Scatter(
        x=filtered_data[filtered_data["patch"] == last_point]["pickrate"],
        y=filtered_data[filtered_data["patch"] == last_point]["winrate"],
        mode="markers",
        marker=dict(
            size=8.0,
            color="black",
            ),

    ))
    
    fig.update_layout(showlegend=False,xaxis_title="Pick Rate (%)", yaxis_title="Win Rate (%)", title="Connected Scatterplot of Pick Rate vs Win Rate Over Patches")
    
    
    if card_select: 
        for trace in fig.data:
            if trace.name == card_select:
                trace.marker.size = 8.0
                trace.line.width = 4.0
                trace.opacity = 1
            else:
                trace.marker.size = 4.0
                trace.line.width = 2.0
                trace.opacity = 0.5
    return fig
