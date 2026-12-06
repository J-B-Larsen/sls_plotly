"""Link version comparisons, card selection, evidence and patch-note context."""

from functools import lru_cache

import pandas as pd
from dash import Input, Output, State, ctx, html, no_update

from sls_plotly import constants
from sls_plotly.Connected_scatterplot import patch_history
from sls_plotly.balance_patches import (
    ASCENSION_STYLES, BUILD_GROUPS, METRICS, build_date, card_label, context_label,
    empty_chart, index_notes, surrounding_builds,
)
from sls_plotly.balance_distributions import paired_changes


def cards_for_pool(card_data, pool):
    color = "silent" if pool == "THE_SILENT" else pool.lower()
    return sorted({name.removesuffix("+1") for name in card_data.loc[card_data.color.eq(color), "name"]})


def select_card(names, current, click=None):
    """Use the clicked card's identifier, never its position in a sorted plot."""
    if click and click.get("points"):
        detail = click["points"][0].get("customdata", [])
        candidate = detail[0].removesuffix("+1") if detail and isinstance(detail[0], str) else None
        if candidate in names:
            return candidate
    if current in names:
        return current
    return "Well-Laid Plans" if "Well-Laid Plans" in names else next(iter(names), None)


def selected_tables(provider, pool, group, ascension, floor):
    levels = (0, 20) if ascension == "compare" else (ascension,)
    if not provider.has_patch_context:
        levels = (None,)
    floor = None if floor == "all" or not provider.has_patch_context else floor
    return {level: provider.get_comparison_per_patch(pool, group, level, floor) for level in levels}


def comparison_versions(versions, before, after):
    if before not in versions or after not in versions or versions.index(before) >= versions.index(after):
        return []
    return versions[versions.index(before):versions.index(after) + 1]


def evidence_table(level, rows, card, before, after, include_sparse):
    row = rows.loc[card] if card in rows.index else pd.Series(dtype=float)
    comparable, supported = bool(row.get("comparable", False)), bool(row.get("supported", False))
    status = "Shown" if supported else (
        "Fewer than 50 picks · " + ("shown hollow" if include_sparse else "hidden")
        if comparable else "No comparable rates")

    def value(column, side, rate=False):
        number = row.get(column + "_" + side, float("nan"))
        return "—" if pd.isna(number) else (f"{number:.1f}%" if rate else f"{number:,.0f}")

    body = []
    for label, column, rate in (("Pick rate", "pickrate", True), ("Win rate among picks", "winrate", True),
                                ("Offers", "total_offers", False), ("Picks", "total_picks", False),
                                ("Picks in winning runs", "picked_wins", False)):
        delta = row.get(column + "_after", float("nan")) - row.get(column + "_before", float("nan"))
        change = f"{delta:+.1f}" if rate and pd.notna(delta) else "—"
        body.append(html.Tr([html.Th(label, scope="row"), html.Td(value(column, "before", rate)),
                             html.Td(value(column, "after", rate)), html.Td(change)],
                            className="bc-rate-row" if rate else ""))
    return html.Div([
        html.Div([html.Strong(ASCENSION_STYLES[level]["label"]),
                  html.Span(status, className="" if supported else "bc-warning")], className="bc-evidence-heading"),
        html.Table([html.Thead(html.Tr([html.Th("Measure"), html.Th(before), html.Th(after), html.Th("Δ pp")])),
                    html.Tbody(body)]),
    ], className="bc-evidence-group")


def notes_in_range(notes, card, builds):
    if not builds:
        return []
    first, last = build_date(builds[0]), build_date(builds[-1])
    return [note for note in notes.values() if card in note["cards"] and first <= note["date"] <= last]


def note_details(notes, card, builds):
    if not notes:
        return html.P("No patch notes name this card in the selected range.", className="bc-muted")
    details = []
    for note in reversed(notes):
        recorded = next((version for version in builds if build_date(version) >= note["date"]), None)
        details.append(html.Div([
            html.Strong(f"{note['date']:%d %b %Y} · {note['patch']}"),
            html.Ul([html.Li(line) for line in note["cards"][card]]),
            html.Small(f"First recorded version on or after this note: {recorded}."),
        ], className="bc-note"))
    return details


def register_balance_callbacks(app, provider, card_data, patch_notes):
    notes = index_notes(patch_notes)

    @lru_cache(maxsize=24)
    def available_versions(pool, group):
        data = provider.get_comparison_per_patch(pool, group)
        present = set(data.loc[data.total_offers.gt(0), "patch"])
        return [version for version in constants.patches_for_group(group) if version in present]

    @lru_cache(maxsize=48)
    def tables_for(pool, group, ascension, floor):
        return selected_tables(provider, pool, group, ascension, floor)

    @app.callback(
        Output("balance-before", "options"), Output("balance-before", "value"),
        Output("balance-after", "options"), Output("balance-after", "value"),
        Output("balance-patch", "options"), Output("balance-patch", "value"),
        Input("balance-pool", "value"), Input("balance-group", "value"), Input("balance-patch", "value"),
        Input("balance-version-overview", "clickData"),
        State("balance-before", "value"), State("balance-after", "value"),
        State("balance-ascension", "value"), State("balance-floor", "value"), State("balance-upgrade", "value"),
    )
    def update_versions(pool, group, patch, click, before, after, ascension, floor, upgrade):
        versions = available_versions(pool, group)
        names = set(cards_for_pool(card_data, pool))
        relevant = {key: note for key, note in notes.items()
                    if names.intersection(note["cards"]) and surrounding_builds(versions, note["date"])}
        options = [{"label": version, "value": version} for version in versions]
        patch_options = [{"label": f"{note['date']:%d %b %Y} · {note['patch']}", "value": key}
                         for key, note in reversed(list(relevant.items()))]
        detail = ((click or {}).get("points") or [{}])[0].get("customdata", [])
        transition = tuple(detail[:2]) if len(detail) >= 5 else None
        valid_click = (transition in list(zip(versions, versions[1:]))
                       and detail[4] == [pool, group, ascension, floor, upgrade]) if transition else False
        if ctx.triggered_id == "balance-version-overview" and valid_click:
            before, after = transition
        elif ctx.triggered_id == "balance-patch" and patch in relevant:
            before, after = surrounding_builds(versions, relevant[patch]["date"])
        else:
            patch = None
            if not comparison_versions(versions, before, after):
                preferred = ("2019-07-05", "2020-01-27")
                if all(version in versions for version in preferred):
                    before, after = preferred
                else:
                    before = versions[-2] if len(versions) > 1 else None
                    after = versions[-1] if versions else None
        # This is a shortcut, not a persistent filter. Clearing it also avoids
        # showing a stale patch label after either endpoint is changed manually.
        return options, before, options, after, patch_options, None

    @app.callback(
        Output("balance-card", "options"), Output("balance-card", "value"),
        Input("balance-pool", "value"), Input("balance-change-0", "clickData"),
        Input("balance-change-20", "clickData"), State("balance-card", "value"),
    )
    def update_card(pool, click0, click20, current):
        names = cards_for_pool(card_data, pool)
        click = {"balance-change-0": click0, "balance-change-20": click20}.get(ctx.triggered_id)
        selected = select_card(names, current, click)
        return [{"label": name, "value": name} for name in names], selected if selected != current else no_update

    @app.callback(
        Output("balance-title", "children"), Output("balance-context", "children"),
        Output("balance-comparison-status", "children"), Output("balance-figure", "figure"),
        Output("balance-evidence", "children"), Output("balance-card-title", "children"),
        Output("balance-patch-detail", "children"),
        Input("balance-before", "value"), Input("balance-after", "value"), Input("balance-card", "value"),
        Input("balance-pool", "value"), Input("balance-group", "value"), Input("balance-ascension", "value"),
        Input("balance-floor", "value"), Input("balance-metric", "value"), Input("balance-upgrade", "value"),
        Input("balance-sparse", "value"),
    )
    def update_details(before, after, card, pool, group, ascension, floor, metric, upgrade, sparse):
        versions = available_versions(pool, group)
        builds = comparison_versions(versions, before, after)
        form = (card or "") + ("+1" if upgrade else "")
        label = card_label(form)
        context = f"{BUILD_GROUPS[group]} · {context_label(ascension, floor)} · {'upgraded' if upgrade else 'original'} cards"
        if not builds:
            message = "Choose two recorded versions, with Before earlier than After."
            chart_message = "Choose two recorded versions.<br>Before must be earlier than After."
            if len(versions) < 2:
                message = (f"Only {len(versions)} recorded version{'s' if len(versions) != 1 else ''} in this release group. "
                           "Choose another release group.")
                chart_message = "At least two versions are needed.<br>Choose another release group."
            return "Card history", context, message, empty_chart(chart_message), html.P(message), label, ""
        tables = tables_for(pool, group, ascension, floor)
        card_tables = {level: data.loc[data.card.eq(form)].set_index("patch") for level, data in tables.items()}
        selected_notes = notes_in_range(notes, card, builds)
        history = patch_history(card_tables, builds, metric, selected_notes)
        evidence = [evidence_table(level, paired_changes(data, before, after, upgrade), form, before, after,
                                   "include" in (sparse or [])) for level, data in tables.items()]
        evidence.append(html.P("— = unavailable. 50 picks is a display filter, not a confidence guarantee.", className="bc-muted"))
        return (f"{label} · {METRICS[metric]}", context, f"{before} → {after} · After minus before",
                history, evidence, label, note_details(selected_notes, card, builds))
