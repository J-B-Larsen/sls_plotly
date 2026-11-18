"""Compare card statistics on either side of a dated patch note."""

from datetime import datetime
from html import escape
from math import ceil

import pandas as pd
import plotly.graph_objects as go


METRICS = {"pickrate": "Pick rate", "winrate": "Win rate among picks"}
FLOOR_LABELS = ["1–8", "9–17", "18–25", "26–34", "35–42", "43–51", "52+"]
BUILD_GROUPS = {"main": "Main releases", "beta": "Beta releases", "all": "All recorded game versions"}
ASCENSION_STYLES = {
    0: {"label": "Ascension 0", "color": "#12655c", "dash": "solid", "symbol": "circle"},
    20: {"label": "Ascension 20", "color": "#854324", "dash": "dash", "symbol": "diamond"},
    None: {"label": "Ascensions 0 + 20 pooled", "color": "#12655c", "dash": "solid", "symbol": "circle"},
}


def card_label(name):
    return name.removesuffix("+1") + " (upgraded)" if name.endswith("+1") else name


def context_label(ascension, floor):
    difficulty = {"compare": "Ascensions 0 and 20 separately", "all": "Ascensions 0 and 20 pooled"}.get(
        ascension, f"Ascension {ascension}"
    )
    floors = "all floor groups" if floor == "all" else f"floors {FLOOR_LABELS[floor]}"
    return f"{difficulty} · {floors}"


def build_date(build):
    return datetime.strptime(build.split("v")[0], "%Y-%m-%d").date()


def visible_builds(versions, window):
    last = len(versions) - 1
    left, right = window or (0, last)
    right = max(0, min(right, last))
    return versions[max(0, min(left, right)):right + 1]


def index_notes(notes):
    entries = {}
    for name, change in notes[["name", "changes"]].itertuples(index=False):
        day = datetime.strptime(change["date"], "%d-%m-%Y").date()
        key = f"{day.isoformat()}|{change['patch']}"
        entry = entries.setdefault(key, {"date": day, "patch": change["patch"], "cards": {}})
        lines = entry["cards"].setdefault(name, [])
        for line in change["lines"]:
            if line not in lines:
                lines.append(line)
    return dict(sorted(entries.items()))


def surrounding_builds(builds, day):
    before = [build for build in builds if build_date(build) < day]
    after = [build for build in builds if build_date(build) > day]
    if before and after:
        return before[-1], after[0]
    return None


def mark_builds(figure, builds, pair):
    for label, build, anchor in zip(("Before", "After"), pair, ("right", "left")):
        index = builds.index(build)
        figure.add_vrect(x0=index - 0.18, x1=index + 0.18, fillcolor="#74869a",
                         opacity=0.16, layer="below", line_width=0)
        figure.add_annotation(x=index, xref="x", y=1, yref="paper", yshift=6,
                              text=f"<b>{label}</b><br>{build}", showarrow=False,
                              xanchor=anchor, yanchor="bottom", font=dict(size=12, color="#485864"))
    figure.update_layout(margin=dict(l=80, r=80, t=90), legend=dict(y=1.26))


def change_text(values):
    before, after = values
    if pd.isna(before) or pd.isna(after):
        return "unavailable"
    return f"{after - before:+.2f} percentage points"


def comparison_changes(tables, names, pair, metric):
    """Keep each difficulty separate, including a missing rate on either side."""
    before, after = pair
    columns = [metric, "total_offers", "total_picks", "picked_wins"]
    result = {}
    for level, data in tables.items():
        cards = data[data["card"].isin(names)]
        first = cards[cards["patch"] == before].set_index("card")[columns]
        last = cards[cards["patch"] == after].set_index("card")[columns]
        rows = first.add_suffix("_before").join(last.add_suffix("_after"), how="outer").reindex(names)
        rows["change"] = rows[metric + "_after"] - rows[metric + "_before"]
        result[level] = rows
    return result


def empty_chart(message):
    figure = go.Figure()
    figure.update_layout(template="plotly_white", margin=dict(l=12, r=12, t=25, b=20))
    figure.update_xaxes(visible=False, range=[0, 1])
    figure.update_yaxes(visible=False, range=[0, 1])
    figure.add_annotation(text=message, x=0.5, y=0.5, xref="paper", yref="paper",
                          showarrow=False, font=dict(size=14, color="#485864"))
    return figure


def rank_cards(tables, names, pair, metric, selected):
    changes = comparison_changes(tables, names, pair, metric)
    scores = pd.concat([rows["change"].abs() for rows in changes.values()], axis=1).max(axis=1)
    order = scores.dropna().sort_index().sort_values(ascending=False, kind="stable").index.tolist()
    if not order:
        return empty_chart("No cards have a rate before and after<br>in the selected context."), 0

    figure = go.Figure()
    before, after = pair
    numerator = "total_picks" if metric == "pickrate" else "picked_wins"
    denominator = "total_offers" if metric == "pickrate" else "total_picks"
    for index, (level, rows) in enumerate(changes.items()):
        style = ASCENSION_STYLES[level]
        offset = (-0.14 if index == 0 else 0.14) if len(changes) == 2 else 0
        rows = rows.reindex(order)
        valid = rows["change"].notna()
        available = rows.loc[valid]
        tips = [
            [name, row[metric + "_before"], row[numerator + "_before"], row[denominator + "_before"],
             row[metric + "_after"], row[numerator + "_after"], row[denominator + "_after"]]
            for name, row in available.iterrows()
        ]
        figure.add_trace(go.Scatter(
            name=style["label"], x=available["change"].tolist(),
            y=[order.index(name) + offset for name in available.index], mode="markers", customdata=tips,
            hovertext=[escape(card_label(name)) for name in available.index],
            marker=dict(color=style["color"], symbol=style["symbol"],
                        size=[13 if name == selected else 9 for name in available.index]),
            hovertemplate=("<b>%{hovertext}</b> · " + style["label"]
                           + "<br>Before · " + before + ": %{customdata[1]:.2f}%"
                           " (%{customdata[2]:,.0f} / %{customdata[3]:,.0f})"
                           "<br>After · " + after + ": %{customdata[4]:.2f}%"
                           " (%{customdata[5]:,.0f} / %{customdata[6]:,.0f})"
                           "<br>Change: %{x:+.2f} percentage points<extra></extra>"),
        ))
        for name in rows.index[~valid]:
            figure.add_annotation(x=1, xref="paper", xshift=8, xanchor="left",
                                  y=order.index(name) + offset, yref="y", text=f"A{level}: —",
                                  showarrow=False, font=dict(size=11, color="#637282"))
    if selected in order:
        index = order.index(selected)
        figure.add_hrect(y0=index - 0.45, y1=index + 0.45, fillcolor="#74869a",
                         opacity=0.12, layer="below", line_width=0)
    limit = max(1, ceil(scores.max() * 1.12))
    figure.update_xaxes(title="Change (percentage points)", range=[-limit, limit],
                         zeroline=True, zerolinecolor="#697782", fixedrange=True, automargin=True)
    figure.update_yaxes(range=[len(order) - 0.5, -0.5], tickmode="array", tickvals=list(range(len(order))),
                         ticktext=[f"<b>{escape(name.removesuffix('+1'))} ◀</b>" if name == selected
                                   else escape(name.removesuffix('+1')) for name in order],
                         showgrid=False, fixedrange=True, automargin=True)
    figure.update_layout(
        template="plotly_white", margin=dict(l=12, r=62, t=40, b=48), clickmode="event",
        font=dict(family="Segoe UI, Arial, sans-serif", size=12, color="#273746"),
        legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", itemclick=False, itemdoubleclick=False),
    )
    return figure, len(order)
