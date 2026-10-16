"""Plotly Sankey diagram construction."""

import plotly.graph_objects as go



def sankey(
    card_data,
    selected_card=None,
):
    """Build a card comparison Sankey diagram."""

    if selected_card is None:
        return go.Figure()

    card1 = card_data[selected_card["x"] == card_data["name"]]
    card2 = card_data[selected_card["y"] == card_data["name"]]

    card1_pickrate = float(card1["pickrate"].iloc[0])
    card2_pickrate = float(card2["pickrate"].iloc[0])
    card1_winrate = float(card1["winrate"].iloc[0])
    card2_winrate = float(card2["winrate"].iloc[0])

    values = [
        card1_pickrate,
        1 - card1_pickrate,
        card2_pickrate,
        1 - card2_pickrate,
        card1_pickrate * card1_winrate,
        card1_pickrate * (1 - card1_winrate),
        (1 - card1_pickrate) * card1_winrate,
        (1 - card1_pickrate) * (1 - card1_winrate),
        card2_pickrate * card2_winrate,
        card2_pickrate * (1 - card2_winrate),
        (1 - card2_pickrate) * card2_winrate,
        (1 - card2_pickrate) * (1 - card2_winrate),
    ]

    figure = go.Figure(
        data=[
            go.Sankey(
                node=dict(
                    label=[
                        card1["name"].iloc[0],
                        card2["name"].iloc[0],
                        f'{card1["name"].iloc[0]} picked',
                        f'{card2["name"].iloc[0]} picked',
                        f'{card1["name"].iloc[0]} not picked',
                        f'{card2["name"].iloc[0]} not picked',
                        "win",
                        "loss",
                    ],
                ),
                link=dict(
                    source=[0,0,1,1,2,2,4,4,3,3,5,5],
                    target=[2,4,3,5,6,7,6,7,6,7,6,7],
                    value=values,
                    label=[f"{value:.1%}" for value in values],
                ),
            )
        ]
    )

    return figure

