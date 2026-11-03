"""Character performance figure construction."""

import plotly.express as px

from sls_plotly.constants import colors_dict


def character_performance(performance_data):
    """Build a distribution chart comparing characters across all runs."""
    if performance_data.empty:
        return px.box(title="Character performance")

    data = performance_data.copy()
    data["character"] = data["character_chosen"].str.title()
    data["victory_label"] = data["victory"].map({True: "Victory", False: "Defeat"})

    figure = px.box(
        data,
        x="character",
        y="floor_reached",
        color="character",
        points="outliers",
        category_orders={
            "character": ["Ironclad", "Silent", "Defect", "Watcher"]
        },
        color_discrete_map={
            character.title(): color
            for character, color in colors_dict.items()
        },
        hover_data={
            "character_chosen": False,
            "character": False,
            "floor_reached": ":.0f",
            "score": ":.0f",
            "ascension_level": True,
            "victory_label": True,
            "build_version": True,
        },
        labels={
            "character": "Character",
            "floor_reached": "Floor reached",
            "victory_label": "Result",
        },
    )
    figure.update_layout(
        title="Character performance across all runs",
        xaxis_title="Character",
        yaxis_title="Floor reached",
        showlegend=False,
    )
    return figure
