"""Plotly parallel categories diagram construction."""

import plotly.graph_objects as go



def parallel(
    card_data,
    selected_card=None,
):
    """Build a card comparison parallel categories diagram."""

    if selected_card is None:
        return go.Figure()

    card1 = card_data[selected_card["x"] == card_data["name"]]
    card2 = card_data[selected_card["y"] == card_data["name"]]

    card1_pickrate = float(card1["pickrate"].iloc[0])
    card2_pickrate = float(card2["pickrate"].iloc[0])
    card1_winrate = float(card1["winrate"].iloc[0])
    card2_winrate = float(card2["winrate"].iloc[0])

    card1_name = card1["name"].iloc[0]
    card2_name = card2["name"].iloc[0]
    card1_label = (
        f"{card1_name}<br>(pick {card1_pickrate:.1%}, win {card1_winrate:.1%})"
    )
    card2_label = (
        f"{card2_name}<br>(pick {card2_pickrate:.1%}, win {card2_winrate:.1%})"
    )
    card_names = [card1_label] * 3 + [card2_label] * 3
    pick_status = ["Picked", "Picked", "Skipped"] * 2
    outcomes = ["Won", "Lost", "Skipped"] * 2
    counts = [
        card1_pickrate * card1_winrate,
        card1_pickrate * (1 - card1_winrate),
        1 - card1_pickrate,
        card2_pickrate * card2_winrate,
        card2_pickrate * (1 - card2_winrate),
        1 - card2_pickrate,
    ]

    line_colors = [0, 1, 2] * 2
    colorscale = [
        [0, "#117733"],
        [0.4999, "#117733"],
        [0.5, "#882255"],
        [0.9999, "#882255"],
        [1, "#88CCEE"],
    ]

    figure = go.Figure(
        data=[
            go.Parcats(
                dimensions=[
                    dict(
                        label="Card",
                        values=card_names,
                        categoryorder="array",
                        categoryarray=[card1_label, card2_label],
                        ticktext=[card1_name, card2_name],
                    ),
                    dict(label="Decision", values=pick_status),
                    dict(label="Result", values=outcomes),
                ],
                line=dict(
                    color=line_colors,
                    colorscale=colorscale,
                    cmin=0,
                    cmax=2,
                ),
                hoveron="color",
                hovertemplate=(
                    "%{category}<br>"
                    "Probability: %{probability:.1%}"
                    "<extra></extra>"
                ),
                counts=counts,
            ),
        ]
    )

    # Keep the full card metrics as the underlying category values, but render
    # only the card names beside the first dimension. This keeps the metrics
    # available to Plotly while avoiding a large fixed left margin.
    figure.update_traces(
        tickfont=dict(size=11),
        labelfont=dict(size=11),
    )
    figure.update_layout(
        margin=dict(l=92, r=12, t=50, b=20),
    )

    return figure
