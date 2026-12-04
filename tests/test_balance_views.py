"""Checks for separate difficulty comparisons and missing observations."""

import unittest
from unittest.mock import patch

import pandas as pd
from dash import Dash, html

from sls_plotly import constants
from sls_plotly.Connected_scatterplot import patch_history
from sls_plotly.balance_callbacks import register_balance_callbacks, select_card, selected_tables
from sls_plotly.balance_patches import comparison_changes, rank_cards, surrounding_builds, build_date
from sls_plotly.data_provider import _patch_rates
from sls_plotly.layout import build_balance_tab
from sls_plotly.patch_vector_callbacks import patch_vector_figure
from sls_plotly.patch_vector_callbacks import register_patch_vector_callbacks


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

    def test_patch_vector_uses_pick_and_win_rate_changes(self):
        figure = patch_vector_figure(
            self.tables,
            ["A"],
            VERSIONS[0],
            VERSIONS[1],
            0,
            "A",
        )
        changes = {
            trace.xaxis: (trace.x[0], trace.y[0])
            for trace in figure.data
            if trace.type == "scatter"
            and isinstance(trace.name, str)
            and trace.name.startswith("Ascension ")
            and len(trace.x) > 0
        }
        self.assertEqual(changes["x"], (-20.0, -25.0))
        self.assertEqual(changes["x2"], (30.0, 15.0))
        self.assertEqual(figure.layout.xaxis.range, figure.layout.xaxis2.range)
        self.assertEqual(figure.layout.yaxis.range, figure.layout.yaxis2.range)
        self.assertEqual(figure.layout.height, 1300)
        self.assertGreater(
            figure.layout.yaxis.domain[0],
            figure.layout.yaxis2.domain[0],
        )
        self.assertEqual(figure.layout.yaxis.scaleanchor, "x")
        self.assertEqual(figure.layout.yaxis2.scaleanchor, "x2")
        self.assertEqual(
            [trace.name for trace in figure.data if trace.showlegend],
            ["Ascension 0", "Ascension 20"],
        )
        self.assertLess(figure.layout.legend.y, 0)
        self.assertEqual(
            sum(trace.marker.symbol == "star" for trace in figure.data if trace.type == "scatter"),
            2,
        )

    def test_patch_vector_shows_each_distribution_and_keeps_ten_per_ascension(self):
        names = [f"Card {index}" for index in range(24)]
        tables = {}
        for level, start in ((0, 0), (20, 12)):
            records = []
            for index, name in enumerate(names[start:start + 12], start=start + 1):
                records.extend([
                    {"card": name, "patch": VERSIONS[0], "pickrate": 0, "winrate": 0},
                    {"card": name, "patch": VERSIONS[1], "pickrate": index, "winrate": 0},
                ])
            tables[level] = pd.DataFrame(records)

        figure = patch_vector_figure(
            tables,
            names,
            VERSIONS[0],
            VERSIONS[1],
            0,
        )

        density = next(
            trace for trace in figure.data
            if trace.type == "histogram2dcontour"
        )
        densities = [
            trace for trace in figure.data
            if trace.type == "histogram2dcontour"
        ]
        individual_traces = [
            trace for trace in figure.data
            if trace.type == "scatter"
            and isinstance(trace.name, str)
            and trace.name.startswith("Ascension ")
            and len(trace.x) > 0
        ]
        self.assertEqual(sum(len(trace.x) for trace in densities), 24)
        self.assertEqual(density.xaxis, "x")
        self.assertEqual(sum(len(trace.x) for trace in individual_traces), 20)
        self.assertTrue(all(len(trace.x) == 10 for trace in individual_traces))
        self.assertEqual(len(figure.layout.shapes), 4)
        self.assertTrue(all(shape.layer == "above" for shape in figure.layout.shapes))
        self.assertEqual(figure.layout.xaxis.range, figure.layout.xaxis2.range)

    def test_patch_vector_shows_one_plot_for_one_selected_ascension(self):
        figure = patch_vector_figure(
            {20: self.tables[20]},
            ["A"],
            VERSIONS[0],
            VERSIONS[1],
            0,
            "A",
        )

        self.assertNotIn("xaxis2", figure.layout.to_plotly_json())
        self.assertEqual(figure.layout.yaxis.scaleanchor, "x")
        self.assertEqual(figure.layout.height, 650)
        ascension_trace = next(
            trace for trace in figure.data
            if trace.name == "Ascension 20"
        )
        self.assertEqual(ascension_trace.xaxis, "x")
        self.assertEqual(
            sum(trace.marker.symbol == "star" for trace in figure.data if trace.type == "scatter"),
            1,
        )

    def test_patch_vector_is_part_of_balance_tab(self):
        tab = build_balance_tab(pd.DataFrame({
            "name": ["Backflip"],
            "color": ["silent"],
        }))
        component_ids = {
            component.id
            for component in tab._traverse()
            if getattr(component, "id", None)
        }
        self.assertIn("patch-vector", component_ids)
        self.assertIn("balance-range", component_ids)
        self.assertNotIn("balance-patch", component_ids)
        self.assertNotIn("vector-pool", component_ids)
        self.assertIn(
            "Patch to investigate",
            [
                component.children
                for component in tab._traverse()
                if getattr(component, "htmlFor", None) == "balance-range"
            ],
        )

    def test_patch_vector_draws_pooled_nan_and_none_levels(self):
        pooled = counts([
            ["A", VERSIONS[0], 100, 40, 20],
            ["A", VERSIONS[1], 100, 60, 30],
        ])
        for pooled_level in ("pooled", None, float("nan")):
            figure = patch_vector_figure(
                {pooled_level: pooled},
                ["A"],
                VERSIONS[0],
                VERSIONS[1],
                0,
            )
            pooled_trace = next(
                trace for trace in figure.data
                if trace.name == "Ascensions 0 + 20 pooled"
            )
            self.assertEqual(pooled_trace.x[0], 20)
            self.assertEqual(pooled_trace.y[0], 0)

    def test_patch_vector_callback_uses_balance_filters_and_range(self):
        app = Dash(__name__, suppress_callback_exceptions=True)
        app.layout = html.Div()

        class Provider:
            has_patch_context = True

            def __init__(self):
                self.calls = []

            def get_comparison_per_patch(self, *args):
                self.args = args
                self.calls.append(args)
                return counts([
                    ["A", VERSIONS[0], 100, 40, 20],
                    ["A", VERSIONS[1], 100, 60, 30],
                    ["A", VERSIONS[2], 100, 70, 40],
                ])

        provider = Provider()
        register_patch_vector_callbacks(app, provider)
        callback = next(
            value
            for value in app.callback_map.values()
            if any(out.component_id == "patch-vector" for out in value["output"])
        )
        input_ids = [item["id"] for item in callback["inputs"]]
        self.assertEqual(input_ids, [
            "balance-pool",
            "balance-group",
            "balance-range",
            "balance-ascension",
            "balance-floor",
            "balance-upgrade",
            "balance-card",
        ])

        def request_vector(ascension):
            return client.post("/_dash-update-component", json={
                "output": next(
                    key for key, value in app.callback_map.items()
                    if any(out.component_id == "patch-vector" for out in value["output"])
                ),
                "outputs": [{"id": out.component_id, "property": out.component_property}
                            for out in callback["output"]],
                "inputs": [
                    {"id": "balance-pool", "property": "value", "value": "THE_SILENT"},
                    {"id": "balance-group", "property": "value", "value": "main"},
                    {"id": "balance-range", "property": "value", "value": [0, 2]},
                    {"id": "balance-ascension", "property": "value", "value": ascension},
                    {"id": "balance-floor", "property": "value", "value": "all"},
                    {"id": "balance-upgrade", "property": "value", "value": 0},
                    {"id": "balance-card", "property": "value", "value": "A"},
                ],
                "state": [],
                "changedPropIds": ["balance-range.value"],
            })
        with patch(
            "sls_plotly.patch_vector_callbacks.constants.patches_for_group",
            return_value=VERSIONS,
        ):
            client = app.server.test_client()
            response = request_vector(0)
            compare_response = request_vector("compare")

        self.assertEqual(response.status_code, 200, response.data)
        single_graph = response.get_json()["response"]["patch-vector"]["children"]
        figure = single_graph["props"]["figure"]
        self.assertEqual(
            figure["layout"]["title"]["text"],
            f"{VERSIONS[0]} <b>→</b> {VERSIONS[2]}",
        )
        self.assertEqual(single_graph["props"]["style"]["height"], "650px")
        self.assertEqual(provider.calls[0], ("THE_SILENT", "main", 0, None))

        self.assertEqual(compare_response.status_code, 200, compare_response.data)
        compare_graphs = compare_response.get_json()["response"]["patch-vector"]["children"]
        self.assertEqual(len(compare_graphs), 2)
        compare_figures = [graph["props"]["figure"] for graph in compare_graphs]
        self.assertTrue(all(figure["layout"]["height"] == 650 for figure in compare_figures))
        self.assertTrue(all(graph["props"]["style"]["height"] == "650px" for graph in compare_graphs))
        self.assertEqual(
            compare_figures[0]["layout"]["xaxis"]["range"],
            compare_figures[1]["layout"]["xaxis"]["range"],
        )
        self.assertEqual(provider.calls[-2:], [
            ("THE_SILENT", "main", 0, None),
            ("THE_SILENT", "main", 20, None),
        ])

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
            {"name": "Unseen", "changes": {"date": "23-01-2019", "patch": "V1.0 - Patch",
                                           "lines": ["Version 1.0 update."]}},
            {"name": "Unseen", "changes": {"date": "01-07-2019", "patch": "V1.1 - Patch",
                                           "lines": ["Version 1.1 update."]}},
            {"name": "Unseen", "changes": {"date": "14-01-2020", "patch": "V2.0 - Major Update",
                                           "lines": ["Version 2.0 update."]}},
        ])
        cards = pd.DataFrame({"name": ["Named", "Other"], "color": ["silent", "silent"]})
        register_balance_callbacks(self.app, Provider(), cards, notes)
        self.client = self.app.server.test_client()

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
            "balance-range": [0, 1], "balance-card": "Other", "balance-pool": "THE_SILENT",
            "balance-group": "main", "balance-ascension": "compare",
            "balance-floor": "all", "balance-metric": "pickrate", "balance-upgrade": 0,
        }
        with patch(
            "sls_plotly.balance_callbacks.constants.patches_for_group",
            return_value=["2019-07-05", "2020-01-27"],
        ):
            result = self.invoke("balance-title", values, "balance-card.value")
        self.assertEqual(result["balance-title"]["children"], "Other · Pick rate")
        self.assertEqual(result["balance-evidence-title"]["children"], "Other · before / after")
        figure = result["balance-ranking"]["figure"]
        self.assertFalse(any("◀" in label for label in figure["layout"]["yaxis"]["ticktext"]))
        table = result["balance-comparison"]["children"]
        cells = table["props"]["children"][1]["props"]["children"][0]["props"]["children"]
        self.assertEqual(cells[1]["props"]["children"][0]["props"]["children"], "10.00%")
        self.assertEqual(cells[2]["props"]["children"][0]["props"]["children"], "30.00%")

    def test_patch_range_marks_every_version(self):
        with patch(
            "sls_plotly.balance_callbacks.constants.patches_for_group",
            return_value=VERSIONS,
        ):
            result = self.invoke("balance-range", {
                "balance-group": "main",
            }, "balance-group.value")
        marks = result["balance-range"]["marks"]
        maximum = result["balance-range"]["max"]
        self.assertEqual({int(index) for index in marks}, set(range(maximum + 1)))
        self.assertEqual(marks["1"]["label"], VERSIONS[1])
        self.assertEqual(marks["0"]["style"]["marginLeft"], "8px")
        self.assertEqual(marks["0"]["style"]["top"], "16px")

    def test_range_displays_patch_notes_for_selected_card(self):
        values = {
            "balance-range": [0, 1], "balance-card": "Named", "balance-pool": "THE_SILENT",
            "balance-group": "main", "balance-ascension": "compare", "balance-floor": "all",
            "balance-metric": "pickrate", "balance-upgrade": 0,
        }
        with patch(
            "sls_plotly.balance_callbacks.constants.patches_for_group",
            return_value=["2019-07-05", "2020-01-27"],
        ):
            result = self.invoke("balance-title", values, "balance-range.value")
        status = result["balance-comparison-status"]["children"]
        self.assertIn("2 patch updates", status[1]["props"]["children"])
        details = result["balance-patch-detail"]["children"]
        self.assertEqual(
            details["props"]["children"][0]["props"]["children"][0]["props"]["children"],
            "14 Jan 2020 · Update",
        )
        self.assertIn("Cards named in selected range", result["balance-ranking-title"]["children"])

    def test_selected_card_patch_notes_mark_before_and_after_builds(self):
        builds = constants.patches_for_group("main")
        values = {
            "balance-range": [0, len(builds) - 1], "balance-card": "Named", "balance-pool": "THE_SILENT",
            "balance-group": "main", "balance-ascension": "compare", "balance-floor": "all",
            "balance-metric": "pickrate", "balance-upgrade": 0,
        }
        for card, patch_date in (("Named", "2020-01-14"), ("Other", "2019-07-01")):
            values["balance-card"] = card
            result = self.invoke("balance-title", values, "balance-card.value")
            shapes = result["balance-figure"]["figure"]["layout"]["shapes"]
            actual_indices = {
                round((float(shape["x0"]) + float(shape["x1"])) / 2)
                for shape in shapes
            }
            update_build = next(
                build for build in builds if build_date(build) >= build_date(patch_date)
            )
            expected_indices = {builds.index(update_build)}
            self.assertEqual(actual_indices, expected_indices)

    def test_card_selector_does_not_depend_on_patch_note_selection(self):
        selector = next(value for value in self.app.callback_map.values()
                        if any(out.component_id == "balance-card" for out in value["output"]))
        self.assertNotIn("balance-patch", [item["id"] for item in selector["inputs"]])
        self.assertNotIn("balance-patch", [item["id"] for item in selector["state"]])

    def test_chart_click_changes_card_and_invalid_pool_selection_is_replaced(self):
        result = self.invoke("balance-card", {
            "balance-pool": "THE_SILENT", "balance-card": "Other",
            "balance-ranking": {"points": [{"customdata": ["Named+1"]}]},
        }, "balance-ranking.clickData")
        self.assertEqual(result["balance-card"]["value"], "Named")
        result = self.invoke("balance-card", {
            "balance-pool": "THE_SILENT", "balance-card": "Missing",
            "balance-ranking": None,
        }, "balance-pool.value")
        self.assertEqual(result["balance-card"]["value"], "Named")


if __name__ == "__main__":
    unittest.main()
