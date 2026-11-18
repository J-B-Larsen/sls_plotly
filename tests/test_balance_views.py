"""Checks for separate difficulty comparisons and missing observations."""

import unittest

import pandas as pd
from dash import Dash, html

from sls_plotly.Connected_scatterplot import patch_history
from sls_plotly.balance_callbacks import register_balance_callbacks, select_card, selected_tables
from sls_plotly.balance_patches import comparison_changes, rank_cards, surrounding_builds, build_date
from sls_plotly.data_provider import _patch_rates


VERSIONS = ["2019-01-01", "2019-02-01", "2019-03-01"]


def counts(records):
    return _patch_rates(pd.DataFrame(records, columns=[
        "card", "patch", "total_offers", "total_picks", "picked_wins",
    ]))


class BalanceViewsTest(unittest.TestCase):
    def setUp(self):
        self.tables = {
            0: counts([
                ["A", VERSIONS[0], 100, 40, 20], ["A", VERSIONS[1], 100, 20, 5],
                ["A", VERSIONS[2], 100, 90, 10],
                ["B", VERSIONS[0], 100, 10, 0], ["B", VERSIONS[1], 100, 20, 0],
                ["C", VERSIONS[0], 100, 0, 0], ["C", VERSIONS[1], 100, 0, 0],
            ]),
            20: counts([
                ["A", VERSIONS[0], 100, 20, 5], ["A", VERSIONS[1], 100, 50, 20],
                ["A", VERSIONS[2], 100, 70, 10],
                ["B", VERSIONS[0], 0, 0, 0], ["B", VERSIONS[1], 100, 10, 0],
                ["C", VERSIONS[0], 0, 0, 0], ["C", VERSIONS[1], 0, 0, 0],
            ]),
        }

    def test_opposite_changes_are_not_pooled(self):
        rows = comparison_changes(self.tables, ["A"], VERSIONS[:2], "pickrate")
        self.assertEqual(rows[0].loc["A", "change"], -20)
        self.assertEqual(rows[20].loc["A", "change"], 30)

    def test_missing_comparison_does_not_become_zero(self):
        figure, shown = rank_cards(self.tables, ["A", "B", "C"], VERSIONS[:2], "pickrate", "A")
        self.assertEqual(shown, 3)
        by_level = {trace.name: {tip[0]: value for tip, value in zip(trace.customdata, trace.x)}
                    for trace in figure.data}
        self.assertEqual(by_level["Ascension 0"]["C"], 0)
        self.assertNotIn("B", by_level["Ascension 20"])
        self.assertNotIn("C", by_level["Ascension 20"])
        self.assertTrue(any(note.text == "A20: —" for note in figure.layout.annotations))

    def test_ranking_uses_largest_absolute_change_in_either_level(self):
        figure, _ = rank_cards(self.tables, ["B", "A"], VERSIONS[:2], "pickrate", "A")
        self.assertIn("A", figure.layout.yaxis.ticktext[0])
        self.assertEqual(figure.layout.xaxis.range[0], -figure.layout.xaxis.range[1])

    def test_measure_switch_changes_both_history_and_ranking(self):
        card_tables = {level: data[data.card == "A"].set_index("patch") for level, data in self.tables.items()}
        history = patch_history(card_tables, VERSIONS, "winrate")
        ranking, _ = rank_cards(self.tables, ["A"], VERSIONS[:2], "winrate", "A")
        self.assertEqual(list(history.data[0].y[:2]), [50, 25])
        self.assertEqual(list(history.data[1].y[:2]), [25, 40])
        self.assertEqual(list(ranking.data[0].x), [-25])
        self.assertEqual(list(ranking.data[1].x), [15])
        self.assertEqual(history.data[0].line.color, ranking.data[0].marker.color)

    def test_range_changes_keep_scale_and_gaps(self):
        data = self.tables[20][self.tables[20].card == "B"].set_index("patch")
        full = patch_history({20: data}, VERSIONS, "pickrate")
        narrow = patch_history({20: data}, VERSIONS[:1], "pickrate")
        self.assertEqual(full.layout.yaxis.range, narrow.layout.yaxis.range)
        self.assertTrue(pd.isna(full.data[0].y[0]))
        self.assertFalse(full.data[0].connectgaps)

    def test_ranking_click_uses_card_identity_not_row_position(self):
        clicked = {"points": [{"y": 1.14, "customdata": ["B+1", 10, 1, 10]}]}
        self.assertEqual(select_card(["A", "B"], {"A", "B"}, "A", clicked, "balance-ranking"), "B")
        self.assertEqual(select_card(["A"], {"A"}, "A", clicked, "balance-ranking"), "A")

    def test_compare_requests_two_difficulties_with_same_floor(self):
        class Provider:
            has_patch_context = True

            def __init__(self):
                self.calls = []

            def get_comparison_per_patch(self, *args):
                self.calls.append(args)
                return args

        provider = Provider()
        result = selected_tables(provider, "IRONCLAD", "beta", "compare", 3)
        self.assertEqual(list(result), [0, 20])
        self.assertEqual(provider.calls, [("IRONCLAD", "beta", 0, 3), ("IRONCLAD", "beta", 20, 3)])

    def test_same_day_ambiguity_is_preserved(self):
        self.assertEqual(surrounding_builds(VERSIONS, build_date(VERSIONS[1])), (VERSIONS[0], VERSIONS[2]))
        self.assertIsNone(surrounding_builds(VERSIONS[:1], build_date(VERSIONS[0])))


class BalanceInteractionTest(unittest.TestCase):
    """Exercise Dash responses and the feedback path that reset manual choices."""

    def setUp(self):
        class Provider:
            has_patch_context = True

            def get_comparison_per_patch(self, pool, group, ascension=None, floor=None):
                return counts([
                    ["Named", "2019-07-05", 100, 40, 20],
                    ["Named", "2020-01-27", 100, 50, 20],
                    ["Other", "2019-07-05", 100, 10, 2],
                    ["Other", "2020-01-27", 100, 30, 6],
                ])

        self.app = Dash(__name__, suppress_callback_exceptions=True)
        self.app.layout = html.Div()
        notes = pd.DataFrame([
            {"name": "Named", "changes": {"date": "14-01-2020", "patch": "Update", "lines": ["Changed cost."]}},
            {"name": "Other", "changes": {"date": "01-07-2019", "patch": "Earlier", "lines": ["Changed effect."]}},
        ])
        cards = pd.DataFrame({"name": ["Named", "Other"], "color": ["silent", "silent"]})
        register_balance_callbacks(self.app, Provider(), cards, notes)
        self.client = self.app.server.test_client()
        self.patch = "2020-01-14|Update"

    def invoke(self, output_id, values, changed):
        key, callback = next((key, value) for key, value in self.app.callback_map.items()
                             if any(out.component_id == output_id for out in value["output"]))
        response = self.client.post("/_dash-update-component", json={
            "output": key,
            "outputs": [{"id": out.component_id, "property": out.component_property}
                        for out in callback["output"]],
            "inputs": [dict(item, value=values[item["id"]]) for item in callback["inputs"]],
            "state": [dict(item, value=values[item["id"]]) for item in callback["state"]],
            "changedPropIds": [changed],
        })
        self.assertEqual(response.status_code, 200, response.data)
        return response.get_json()["response"]

    def test_manual_card_selection_updates_evidence_without_reset_path(self):
        values = {
            "balance-range": [0, 17], "balance-card": "Other", "balance-pool": "THE_SILENT",
            "balance-group": "main", "balance-patch": self.patch, "balance-ascension": "compare",
            "balance-floor": "all", "balance-metric": "pickrate", "balance-upgrade": 0,
        }
        result = self.invoke("balance-title", values, "balance-card.value")
        self.assertEqual(result["balance-title"]["children"], "Other · Pick rate")
        self.assertEqual(result["balance-evidence-title"]["children"], "Other · before / after")
        figure = result["balance-ranking"]["figure"]
        self.assertFalse(any("◀" in label for label in figure["layout"]["yaxis"]["ticktext"]))
        table = result["balance-comparison"]["children"]
        cells = table["props"]["children"][1]["props"]["children"][0]["props"]["children"]
        self.assertEqual(cells[1]["props"]["children"][0]["props"]["children"], "10.00%")
        self.assertEqual(cells[2]["props"]["children"][0]["props"]["children"], "30.00%")

        # A card change must not feed back through regenerated note controls and
        # write the patch or card selector. Traverse all downstream callbacks.
        reached, pending = set(), ["balance-card.value"]
        while pending:
            source = pending.pop()
            for callback in self.app.callback_map.values():
                if source not in [item["id"] + "." + item["property"] for item in callback["inputs"]]:
                    continue
                for out in callback["output"]:
                    target = out.component_id + "." + out.component_property
                    if target not in reached:
                        reached.add(target)
                        pending.append(target)
        self.assertNotIn("balance-patch.value", reached)
        self.assertNotIn("balance-card.value", reached)

    def test_refreshing_patch_options_does_not_reselect_the_same_patch(self):
        result = self.invoke("balance-patch", {
            "balance-pool": "THE_SILENT", "balance-group": "main", "balance-patch": self.patch,
        }, "balance-group.value")
        self.assertNotIn("value", result["balance-patch"])

    def test_patch_change_keeps_card_even_when_not_named_in_patch(self):
        self.assertEqual(select_card(["Named", "Other"], {"Named"}, "Other", None, "balance-patch"), "Other")
        selector = next(value for value in self.app.callback_map.values()
                        if any(out.component_id == "balance-card" for out in value["output"]))
        self.assertNotIn("balance-patch", [item["id"] for item in selector["inputs"]])
        result = self.invoke("balance-title", {
            "balance-range": [0, 17], "balance-card": "Other", "balance-pool": "THE_SILENT",
            "balance-group": "main", "balance-patch": self.patch, "balance-ascension": "compare",
            "balance-floor": "all", "balance-metric": "pickrate", "balance-upgrade": 0,
        }, "balance-patch.value")
        self.assertEqual(result["balance-title"]["children"], "Other · Pick rate")
        self.assertEqual(result["balance-patch-detail"]["children"][1]["props"]["children"],
                         "Other is not named in this patch.")

    def test_chart_click_changes_card_and_invalid_pool_selection_is_replaced(self):
        result = self.invoke("balance-card", {
            "balance-pool": "THE_SILENT", "balance-patch": self.patch, "balance-card": "Other",
            "balance-ranking": {"points": [{"customdata": ["Named+1"]}]},
        }, "balance-ranking.clickData")
        self.assertEqual(result["balance-card"]["value"], "Named")
        result = self.invoke("balance-card", {
            "balance-pool": "THE_SILENT", "balance-patch": self.patch, "balance-card": "Missing",
            "balance-ranking": None,
        }, "balance-pool.value")
        self.assertEqual(result["balance-card"]["value"], "Named")


if __name__ == "__main__":
    unittest.main()
