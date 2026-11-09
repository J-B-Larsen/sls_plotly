import plotly.graph_objects as go
import numpy as np
import plotly.express as px
import sls_plotly.constants as constants



def create_connected_scatterplot(data, patch_range=(1, 10), card_select=None, build_versions="main"):
    if build_versions == "main":
        patches = constants.main_versions
    elif build_versions == "beta":
        patches = constants.beta_versions
    else:
        patches = constants.build_versions

    version_indices = {
        version: index for index, version in enumerate(patches)
    }
    patch_indices = data["patch"].map(version_indices)
    filtered_data = data[
        patch_indices.between(*patch_range)
    ]
    
    print(f"Filtered data for patches {patch_range}:")
    print(filtered_data)
    
    fig = px.line(
        filtered_data,
        x="pickrate",
        y="winrate",
        color="card",
        line_group="card",
        markers=True,
        hover_data=["patch"],
        range_x=[0, 100],
        range_y=[0, 100],    
    )

    last_point = patches[patch_range[1]]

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
                trace.opacity = 0.1
                trace.line.color = "lightgray"
    return fig
