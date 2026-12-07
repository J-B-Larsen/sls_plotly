"""Linked views for investigating card changes around patches."""

from math import ceil, floor

from dash import Input, Output, State, ctx, html, no_update
from flask import app
import pandas as pd

from sls_plotly import constants
from sls_plotly.Connected_scatterplot import patch_history
from sls_plotly.balance_patches import (
    ASCENSION_STYLES, BUILD_GROUPS, METRICS, build_date, card_label, context_label,
    empty_chart, index_notes, mark_builds, rank_cards, visible_builds,
)
from sls_plotly.layout import patch_slider_marks


def _cards_for_pool(card_data, pool):
    color = "silent" if pool == "THE_SILENT" else pool.lower()
    return sorted({name.removesuffix("+1") for name in card_data.loc[card_data["color"] == color, "name"]})


def _notes_for_range(balance_notes, builds):
    first, last = build_date(builds[0]), build_date(builds[-1])
    return {
        key: note for key, note in balance_notes.items()
        if first <= note["date"] <= last
    }


def note_title(note):
    return f"{note['date']:%d %b %Y} · {note['patch']}"


def selected_tables(provider, pool, group, floor):
    levels = (0, 20) if provider.has_patch_context else (None,)
    if not provider.has_patch_context:
        floor = "all"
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


def patch_details(notes, name):
    entries = [
        (note, note["cards"][name])
        for note in notes.values()
        if name in note["cards"]
    ]
    if not entries:
        return html.P(f"No recorded updates for {card_label(name)} in this range.")
    return html.Ul([
        html.Li([
            html.Strong(note_title(note)),
            html.Ul([html.Li(line) for line in lines]),
        ])
        for note, lines in entries
    ])


def register_balance_callbacks(app, provider,card_data, patch_notes):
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
        Input("balance-pool", "value"), 
    )
    def balance_cards(pool):
        cards = pool_cards(pool)
        options = [{"label": name, "value": name} for name in cards]
        first_card = sorted(cards)[0] if cards else None
        return options, first_card


    @app.callback(
        Output("balance-range", "max"), Output("balance-range", "value"), Output("balance-range", "marks"),
        Input("balance-group", "value"), Input("balance-figure", "relayoutData"),
        State("balance-range", "value"),
    )
    def balance_slider(group, relayout, window):
        builds = constants.patches_for_group(group)
        last = len(builds) - 1
        if ctx.triggered_id == "balance-figure":
            # Plotly reports category coordinates relative to the displayed slice.
            relayout = relayout or {}
            if not window or not all(key in relayout for key in ("xaxis.range[0]", "xaxis.range[1]")):
                return no_update, no_update, no_update
            left, right = sorted((relayout["xaxis.range[0]"], relayout["xaxis.range[1]"]))
            start = min(window[1], max(window[0], window[0] + ceil(left)))
            end = min(window[1], max(window[0], window[0] + floor(right)))
            if start > end:
                start = end = window[0] + round((left + right) / 2)
            return no_update, [start, end], no_update
        return last, [0, last], patch_slider_marks(builds)

    @app.callback(
        Output("balance-title", "children"), Output("balance-context", "children"),
        Output("balance-window", "children"), Output("balance-figure", "figure"),
        Output("balance-comparison-status", "children"),
        Output("balance-patch-detail", "children"),
        Input("balance-range", "value"), Input("balance-card", "value"), Input("balance-pool", "value"),
        Input("balance-group", "value"),
        Input("balance-floor", "value"), Input("balance-metric", "value"), Input("balance-upgrade", "value"),
    )
    def update_balance(window, card, pool, group, floor, metric, upgrade):
        builds = visible_builds(constants.patches_for_group(group), window)
        tables = selected_tables(provider, pool, group, floor)
        form = card + ("+1" if upgrade else "")
        card_tables = {level: data[data["card"] == form].set_index("patch") for level, data in tables.items()}
        figure = patch_history(card_tables, builds, metric)
        context = f"{BUILD_GROUPS[group]} · {context_label(provider.has_patch_context, floor)}"
        title = f"{card_label(form)} · {METRICS[metric]}"
        version_range = f"{builds[0]} – {builds[-1]} · {len(builds)} versions"
        if len(builds) == 1:
            version_range = f"{builds[0]} · 1 version"

        notes = _notes_for_range(balance_notes, builds)
        details = patch_details(notes, card)
       

        pair = (builds[0], builds[-1])
        
        ## marks the builds that have notes for the selected card in the range
        update_builds = set()
        for note in notes.values():
            if card not in note["cards"]:
                continue
            update_build = next(
                (build for build in builds if build_date(build) >= note["date"]),
                None,
            )
            if update_build:
                update_builds.add(update_build)
        if update_builds:
            mark_builds(
                figure,
                builds,
                [build for build in builds if build in update_builds],
            )

        ## Compose the status message at the top of the comparison table and patch details.
        gap = (build_date(pair[1]) - build_date(pair[0])).days
        status = [html.Strong(f"{gap} days between endpoints")]
        patch_update_count = "patch update" if len(notes) == 1 else "patch updates"
        status.append(html.Span(f"{len(notes)} {patch_update_count} in the selected range."))
        if group == "all":
            tracks = ["main" if build in constants.main_versions else "beta" if build in constants.beta_versions
                      else "unclassified" for build in pair]
            status.append(html.Span(f"Release groups: {tracks[0]} → {tracks[1]}."))
   
        return (title, context, version_range, figure, status, 
                details)
