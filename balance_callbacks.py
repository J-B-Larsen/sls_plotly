"""Linked views for investigating card changes around patches."""

from dash import Input, Output, State, ctx, html, no_update
import pandas as pd

from sls_plotly import constants
from sls_plotly.Connected_scatterplot import patch_history
from sls_plotly.balance_patches import (
    ASCENSION_STYLES, BUILD_GROUPS, METRICS, build_date, card_label, context_label,
    empty_chart, index_notes, mark_builds, rank_cards, surrounding_builds, visible_builds,
)


def _cards_for_pool(card_data, pool):
    color = "silent" if pool == "THE_SILENT" else pool.lower()
    return sorted({name.removesuffix("+1") for name in card_data.loc[card_data["color"] == color, "name"]})


def _notes_for_window(balance_notes, builds, names):
    first, last = build_date(builds[0]), build_date(builds[-1])
    return {key: note for key, note in balance_notes.items()
            if first <= note["date"] <= last and names.intersection(note["cards"])}


def note_title(note):
    return f"{note['date']:%d %b %Y} · {note['patch']}"


def selected_tables(provider, pool, group, ascension, floor):
    # Never pool the two difficulties when the user asks to compare them.
    levels = (0, 20) if ascension == "compare" else (ascension,)
    if not provider.has_patch_context:
        levels = (None,)
    return {level: provider.get_comparison_per_patch(pool, group, level, None if floor == "all" else floor)
            for level in levels}


def select_card(cards, named, selected, clicked, trigger):
    if trigger == "balance-ranking" and clicked:
        points = clicked.get("points", [])
        if points and points[0].get("customdata"):
            candidate = points[0]["customdata"][0].removesuffix("+1")
            if candidate in cards:
                return candidate
    if selected not in cards:
        return sorted(named)[0] if named else ("Backflip" if "Backflip" in cards else cards[0])
    return selected


def _count(value):
    return f"{int(value):,}" if pd.notna(value) else "—"


def _rate(value):
    return f"{value:.2f}%" if pd.notna(value) else "Unavailable"


def comparison_table(card_tables, pair, metric):
    numerator, denominator = ("total_picks", "total_offers") if metric == "pickrate" else ("picked_wins", "total_picks")
    body = []
    for level, card_data in card_tables.items():
        rows = card_data.reindex(pair)
        cells = [html.Th(ASCENSION_STYLES[level]["label"], scope="row")]
        for _, row in rows.iterrows():
            cells.append(html.Td([
                html.Strong(_rate(row[metric])),
                html.Small(f"{_count(row[numerator])} / {_count(row[denominator])}"),
            ]))
        first, last = rows[metric].tolist()
        change = f"{last - first:+.2f}" if pd.notna(first) and pd.notna(last) else "—"
        cells.append(html.Td(change, className="balance-delta"))
        body.append(html.Tr(cells))
    return html.Table([
        html.Thead(html.Tr([html.Th("Difficulty", scope="col"), html.Th("Before", scope="col"),
                            html.Th("After", scope="col"),
                            html.Th(["Change", html.Br(), "percentage points"], scope="col")])),
        html.Tbody(body),
    ])


def patch_detail(note, notes, patch, name, pair):
    lines = note["cards"].get(name, [])
    result = [html.Strong(note_title(note))]
    result.append(html.Ul([html.Li(line) for line in lines]) if lines
                  else html.P(f"{name} is not named in this patch."))
    if pair:
        first, last = [build_date(version) for version in pair]
        others = [entry for key, entry in notes.items()
                  if key != patch and name in entry["cards"] and first <= entry["date"] <= last]
        if others:
            result.append(html.Details([
                html.Summary(f"Other notes for this card in the interval ({len(others)})"),
                *[html.Div([html.Strong(note_title(entry)), html.Ul([
                    html.Li(line) for line in entry["cards"][name]
                ])]) for entry in others],
            ]))
    return result


def register_balance_callbacks(app, provider, card_data, patch_notes):
    balance_notes = index_notes(patch_notes)
    pool_card_cache = {}

    def pool_cards(pool):
        if pool not in pool_card_cache:
            data = provider.get_comparison_per_patch(pool, "all")
            offered = set(data.loc[data["total_offers"] > 0, "card"].str.removesuffix("+1"))
            pool_card_cache[pool] = [name for name in _cards_for_pool(card_data, pool) if name in offered]
        return pool_card_cache[pool]

    @app.callback(
        Output("balance-card", "options"), Output("balance-card", "value"),
        Input("balance-pool", "value"), Input("balance-ranking", "clickData"),
        State("balance-patch", "value"), State("balance-card", "value"),
    )
    def balance_cards(pool, clicked, patch, selected):
        cards = pool_cards(pool)
        named = set(balance_notes.get(patch, {}).get("cards", {})).intersection(cards)
        chosen = select_card(cards, named, selected, clicked, ctx.triggered_id)
        return [{"label": name, "value": name} for name in cards], chosen if chosen != selected else no_update

    @app.callback(
        Output("balance-range", "max"), Output("balance-range", "value"), Output("balance-range", "marks"),
        Input("balance-group", "value"), Input("balance-reset-range", "n_clicks"),
    )
    def balance_slider(group, reset_clicks):
        builds = constants.patches_for_group(group)
        last = len(builds) - 1
        return last, [0, last], {0: builds[0], last: builds[last]}

    @app.callback(
        Output("balance-patch", "options"), Output("balance-patch", "value"),
        Input("balance-pool", "value"), Input("balance-group", "value"),
        State("balance-patch", "value"),
    )
    def patch_choices(pool, group, selected):
        builds = constants.patches_for_group(group)
        notes = _notes_for_window(balance_notes, builds, set(pool_cards(pool)))
        previous = selected
        if selected not in notes:
            comparable = [key for key, note in notes.items() if surrounding_builds(builds, note["date"])]
            selected = comparable[-1] if comparable else next(iter(notes), None)
        options = [{"label": note_title(note), "value": key} for key, note in reversed(notes.items())]
        return options, selected if selected != previous else no_update

    @app.callback(
        Output("balance-title", "children"), Output("balance-context", "children"),
        Output("balance-window", "children"), Output("balance-figure", "figure"),
        Output("balance-comparison-status", "children"), Output("balance-comparison", "children"),
        Output("balance-patch-detail", "children"), Output("balance-ranking", "figure"),
        Output("balance-ranking", "style"), Output("balance-rank-caption", "children"),
        Output("balance-evidence-title", "children"), Output("balance-ranking-title", "children"),
        Output("balance-count-definition", "children"),
        Input("balance-range", "value"), Input("balance-card", "value"), Input("balance-pool", "value"),
        Input("balance-group", "value"), Input("balance-patch", "value"), Input("balance-ascension", "value"),
        Input("balance-floor", "value"), Input("balance-metric", "value"), Input("balance-upgrade", "value"),
    )
    def update_balance(window, card, pool, group, patch, ascension, floor, metric, upgrade):
        builds = visible_builds(constants.patches_for_group(group), window)
        tables = selected_tables(provider, pool, group, ascension, floor)
        form = card + ("+1" if upgrade else "")
        card_tables = {level: data[data["card"] == form].set_index("patch") for level, data in tables.items()}
        figure = patch_history(card_tables, builds, metric)
        context = f"{BUILD_GROUPS[group]} · {context_label(ascension, floor)}"
        if not provider.has_patch_context:
            context = f"{BUILD_GROUPS[group]} · Ascensions 0 and 20 pooled · all floor groups"
        title = f"{card_label(form)} · {METRICS[metric]}"
        version_range = f"{builds[0]} – {builds[-1]} · {len(builds)} versions"
        if len(builds) == 1:
            version_range = f"{builds[0]} · 1 version"
        evidence_title = f"{card_label(form)} · before / after"
        ranking_title = "Cards named in patch · " + METRICS[metric].lower()
        definition = ("Counts: picks / offers." if metric == "pickrate"
                      else "Counts: picks in winning runs / all picks. Counts card choices, not distinct runs.")
        names = set(pool_cards(pool))
        note = _notes_for_window(balance_notes, constants.patches_for_group(group), names).get(patch)
        if note is None:
            message = "Choose a patch to compare the recorded game versions around it."
            return (title, context, version_range, figure, message, html.P("No patch selected."),
                    html.P("Choose a patch above."), empty_chart("Choose a patch to see card changes."),
                    {"height": "220px"}, "", evidence_title, ranking_title, definition)

        pair = surrounding_builds(builds, note["date"])
        details = patch_detail(note, balance_notes, patch, card, pair)
        if pair is None:
            message = "No recorded game version on both sides of this patch. Widen the range or choose another patch."
            return (title, context, version_range, figure, message, html.P("No before/after pair in this range."),
                    details, empty_chart("Widen the range to include versions<br>before and after the patch."),
                    {"height": "220px"}, "", evidence_title, ranking_title, definition)

        mark_builds(figure, builds, pair)
        gap = (build_date(pair[1]) - build_date(pair[0])).days
        status = [html.Strong(f"Before {pair[0]} → After {pair[1]} · {gap} days apart")]
        if any(build_date(build) == note["date"] for build in builds):
            status.append(html.Span("Same-day versions skipped because their order relative to the note is unknown."))
        if group == "all":
            tracks = ["main" if build in constants.main_versions else "beta" if build in constants.beta_versions
                      else "unclassified" for build in pair]
            status.append(html.Span(f"Release groups: {tracks[0]} → {tracks[1]}."))
        named_cards = sorted(name + ("+1" if upgrade else "") for name in note["cards"] if name in names)
        ranking, shown = rank_cards(tables, named_cards, pair, metric, form)
        sort_label = "Largest absolute change in either Ascension first." if len(tables) == 2 else "Largest absolute change first."
        caption = f"{shown} of {len(named_cards)} named cards have a comparison. "
        if shown:
            caption += sort_label + " Select a dot to inspect a card. — means unavailable, not zero."
        if shown < len(named_cards):
            unavailable = [card_label(name) for name in named_cards if not any(
                data.loc[(data["card"] == name) & data["patch"].isin(pair), metric].notna().sum() == 2
                for data in tables.values()
            )]
            caption += " No comparison available for: " + ", ".join(unavailable) + "."
        return (title, context, version_range, figure, status, comparison_table(card_tables, pair, metric),
                details, ranking, {"height": f"{max(220, shown * 42 + 100)}px"}, caption,
                evidence_title, ranking_title, definition)
