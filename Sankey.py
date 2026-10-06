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
    
    

    
    figure = go.Figure(
        data=[
            go.Sankey(
                node=dict(
                    label=[card1["name"].values[0], card2["name"].values[0], "picked", "picked", "not_picked", "not_picked", "win", "loss", ],

                ),
                link=dict(
                    source=[0,0,1,1,2,2,4,4,3,3,5,5],
                    target=[2,4,3,5,6,7,6,7,6,7,6,7],
                    value=[card1["pickrate"].values[0],
                           1 - card1["pickrate"].values[0], 
                           card2["pickrate"].values[0],
                           1 - card2["pickrate"].values[0],
                           
                           card1["winrate"].values[0] , 
                           (1 - card1["winrate"].values[0]), 
                            card1["winrate"].values[0] , 
                           (1 - card1["winrate"].values[0]), 
                           
                           card2["winrate"].values[0] , 
                           (1 - card2["winrate"].values[0]),
                            card2["winrate"].values[0] , 
                           (1 - card2["winrate"].values[0]) ],
                     label=[card1["pickrate"].values[0],
                                               1 - card1["pickrate"].values[0], 
                                               card2["pickrate"].values[0],
                                               1 - card2["pickrate"].values[0],
                                               
                                               card1["winrate"].values[0] , 
                                               (1 - card1["winrate"].values[0]), 
                                                card1["winrate"].values[0] , 
                                               (1 - card1["winrate"].values[0]), 
                                               
                                               card2["winrate"].values[0] , 
                                               (1 - card2["winrate"].values[0]),
                                                card2["winrate"].values[0] , 
                                               (1 - card2["winrate"].values[0]) ],
                                        
                ),
            )
        ]
    )

    return figure               

