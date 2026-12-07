"""Card inspection should preserve zoom and ignore clicks on density layers."""

import json
import unittest
from unittest.mock import Mock

import pandas as pd
from dash import Dash, html

from sls_plotly.card_explorer_callbacks import register_card_explorer_callbacks
from sls_plotly.patch_vector_callbacks import register_patch_vector_callbacks


class CardInspectionTest(unittest.TestCase):
    def setUp(self):
        self.app = Dash(__name__, suppress_callback_exceptions=True)
        self.app.layout = html.Div()
        self.client = self.app.server.test_client()

    def test_explorer_inspection_keeps_zoom_and_updates_highlight(self):
        provider = Mock()
        provider.get_context_config.return_value = {"hp_bucket_size": 5}
        data = pd.DataFrame([dict(name="Backflip", color="silent", rarity="Common",
                                  total_offers=100, total_picks=30, pickrate=0.3, winrate=0.2)])
        provider.get_card_explorer_data.return_value = data
        register_card_explorer_callbacks(self.app, provider, data)
        zoom = {"xaxis.range[0]": 0.1, "xaxis.range[1]": 0.4,
                "yaxis.range[0]": 0.15, "yaxis.range[1]": 0.3}
        key = next(k for k in self.app.callback_map if "pick/winrate.figure" in k)
        callback = self.app.callback_map[key]
        response = self.client.post("/_dash-update-component", json={
            "output": key,
            "outputs": [dict(id=o.component_id, property=o.component_property) for o in callback["output"]],
            "inputs": [dict(item, value=value) for item, value in
                       zip(callback["inputs"], ["Backflip", "all", None], strict=True)],
            "state": [dict(id="pick/winrate", property="relayoutData", value=zoom)],
            "changedPropIds": ["card-select-explorer.value"],
        })
        self.assertEqual(response.status_code, 200, response.data)
        ops = response.json["response"]["pick/winrate"]["figure"]["operations"]
        edits = {tuple(op["location"]): op["params"]["value"] for op in ops}
        self.assertEqual(edits["layout", "xaxis", "range"], [0.1, 0.4])
        self.assertEqual(edits["layout", "yaxis", "range"], [0.15, 0.3])
        self.assertEqual(edits["layout", "annotations"][0]["text"], "Backflip")

    def test_balance_only_inspects_card_points_in_clicked_panel(self):
        register_patch_vector_callbacks(self.app, Mock())
        key = next(k for k in self.app.callback_map if k.startswith("balance-card.value"))
        panels = [dict(panel=i, type="balance-scatter") for i in range(2)]
        changed = json.dumps(panels[1], separators=(",", ":"), sort_keys=True) + ".clickData"
        for point, expected in (({"customdata": "Backflip"}, "Backflip"), ({"z": 4}, None)):
            clicks = [{"points": [{"customdata": "Other"}]}, {"points": [point]}]
            response = self.client.post("/_dash-update-component", json={
                "output": key, "outputs": dict(id="balance-card", property="value"),
                "inputs": [[dict(id=panel, property="clickData", value=click)
                            for panel, click in zip(panels, clicks)]],
                "state": [], "changedPropIds": [changed],
            })
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.json["response"].get("balance-card", {}).get("value"), expected)
