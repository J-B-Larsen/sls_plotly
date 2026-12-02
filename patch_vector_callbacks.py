"""Two-dimensional card change vectors between two recorded patches."""

from html import escape

import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output

from sls_plotly import constants
from sls_plotly.balance_patches import BUILD_GROUPS, empty_chart


def _normalize_level(level):
    """Represent pooled data consistently and normalize numeric level values."""
    if level is None:
        return "pooled"
    try:
        if pd.isna(level):
            return "pooled"
    except (TypeError, ValueError):
        pass
    if isinstance(level, str) and level.lower() in ("pooled", "all", "none"):
        return "pooled"
    try:
        numeric = int(level)
        if numeric in (0, 20):
            return numeric
    except (TypeError, ValueError):
        pass
    return str(level)


def _level_matches(value, level):
    """Compare a row level with a table key, including None and NaN variants."""
    normalized_value = _normalize_level(value)
    normalized_level = _normalize_level(level)
    return normalized_value == normalized_level


def patch_vector_figure(tables, card_names, from_patch, to_patch, upgrade,card):
    """Create a scatter/quiver-style graph of patch-to-patch card changes."""
    suffix = "+1" if upgrade else ""
    names = [name + suffix for name in card_names]

    rows = []
    for level, data in tables.items():
        by_card = data[data["card"].isin(names)].set_index(["card", "patch"])
        for name in names:
            try:
                before = by_card.loc[(name, from_patch)]
                after = by_card.loc[(name, to_patch)]
            except KeyError:
                continue
            pick_change = after["pickrate"] - before["pickrate"]
            win_change = after["winrate"] - before["winrate"]
            if pd.isna(pick_change) or pd.isna(win_change):
                continue
            rows.append({
                "level": _normalize_level(level),
                "card": name.removesuffix("+1"),
                "pick_change": pick_change,
                "win_change": win_change,
            })

    if not rows:
        return empty_chart("No comparable cards in this patch pair.")

    changes = pd.DataFrame(rows)
    changes["vector_length"] = (
        changes["pick_change"] ** 2 + changes["win_change"] ** 2
    ) ** 0.5
    largest = changes.nlargest(10, "vector_length")
    limit = max(
        1,
        *(abs(float(value)) for value in (
            largest["pick_change"].to_numpy().tolist()
            + largest["win_change"].to_numpy().tolist()
        )),
    ) * 1.15

    figure = go.Figure()
    levels = list(tables)
    colors = {0: "#12655c", 20: "#854324", "pooled": "#4477AA"}

    figure.add_trace(go.Histogram2dContour(
        x=changes["pick_change"],
        y=changes["win_change"],
        xbins=dict(start=-limit, end=limit, size=2 * limit / 12),
        ybins=dict(start=-limit, end=limit, size=2 * limit / 12),
        ncontours=5,
        contours=dict(coloring="fill", showlines=False),
        colorscale="Blues",
        colorbar=dict(title="Card density"),
        name="Overall change distribution",
        showlegend=False,
        hovertemplate=(
            "Pick-rate change: %{x:+.2f} pp"
            "<br>Win-rate change: %{y:+.2f} pp"
            "<br>Cards: %{z}<extra></extra>"
        ),
    ))

    for level in levels:
        normalized_level = _normalize_level(level)
        level_rows = changes[
            changes["level"].apply(lambda value: _level_matches(value, normalized_level))
        ]
        level_rows = level_rows[level_rows.index.isin(largest.index)]
        if level_rows.empty:
            continue
        label = (
            "Ascension 0"
            if normalized_level == 0
            else "Ascension 20"
            if normalized_level == 20
            else "Ascensions 0 + 20 pooled"
        )
        customdata = level_rows[["card"]].to_numpy()
        figure.add_trace(go.Scatter(
            x=level_rows["pick_change"],
            y=level_rows["win_change"],
            mode="markers",
            name=label,
            text=[escape(card) for card in level_rows["card"]],
            customdata=customdata,
            marker=dict(
                color=colors.get(normalized_level, "#4477AA"),
                size=11,
                line=dict(width=1, color="white"),
            ),
            hovertemplate=(
                "<b>%{text}</b><br>"
                "Pick-rate change: %{x:+.2f} pp"
                "<br>Win-rate change: %{y:+.2f} pp"
                "<extra>" + escape(label) + "</extra>"
            ),
        ))

        for row in level_rows.itertuples(index=False):
            figure.add_annotation(
                x=row.pick_change,
                y=row.win_change,
                ax=0,
                ay=0,
                xref="x",
                yref="y",
                axref="x",
                ayref="y",
                showarrow=True,
                arrowhead=2,
                arrowsize=0.75,
                arrowwidth=1,
                opacity=0.38,
                arrowcolor=colors.get(normalized_level, "#4477AA"),
            )

    figure.update_layout(
        template="plotly_white",
        height=650,
        margin=dict(l=70, r=40, t=55, b=65),
        title=dict(
            text=f"{from_patch} <b>→</b> {to_patch}",
            x=0.02,
            xanchor="left",
        ),
        legend=dict(
            orientation="h",
            y=1.02,
            yanchor="bottom",
        ),
        shapes=[
            dict(
                type="line",
                xref="x",
                yref="paper",
                x0=0,
                x1=0,
                y0=0,
                y1=1,
                layer="above",
                line=dict(color="#697782", width=1.5),
            ),
            dict(
                type="line",
                xref="paper",
                yref="y",
                x0=0,
                x1=1,
                y0=0,
                y1=0,
                layer="above",
                line=dict(color="#697782", width=1.5),
            ),
        ],
    )
    figure.update_xaxes(
        title="Change in pick rate (percentage points)",
        range=[-limit, limit],
        zeroline=False,
        gridcolor="#dfe5e8",
    )
    figure.update_yaxes(
        title="Change in win rate among picks (percentage points)",
        range=[-limit, limit],
        zeroline=False,
        gridcolor="#dfe5e8",
    )

    if card in largest["card"].values:
        card_row = largest[largest["card"] == card].iloc[0]
        figure.add_trace(go.Scatter(
            x=[card_row["pick_change"]],
            y=[card_row["win_change"]],
            mode="markers+text",
            marker=dict(color=colors.get(normalized_level, "#4477AA"),line=dict(width=2,
                                        color='DarkSlateGrey'), size=20, symbol="star"),
            text=[card_row["card"]],
            textposition="top right",
        ))

    return figure


def register_patch_vector_callbacks(app, provider):
    """Register the patch vector against the balance tab's shared controls."""

    @app.callback(
        Output("patch-vector", "figure"),
        Output("vector-status", "children"),
        Input("balance-pool", "value"),
        Input("balance-group", "value"),
        Input("balance-range", "value"),
        Input("balance-ascension", "value"),
        Input("balance-floor", "value"),
        Input("balance-upgrade", "value"),
        Input("balance-card", "value"),
    )
    def update_patch_vector(pool, group, version_range, ascension, floor, upgrade, card):
        builds = constants.patches_for_group(group)
        if not version_range or len(version_range) < 2:
            figure = empty_chart("Select a range spanning two versions.")
            return figure, "Select a version range to compare."
        start, end = sorted(
            max(0, min(int(index), len(builds) - 1))
            for index in version_range[:2]
        )
        from_patch, to_patch = builds[start], builds[end]
        if from_patch == to_patch:
            figure = empty_chart("Choose two different patches.")
            return figure, "Select a version range spanning two different patches."

        floor_filter = None if floor == "all" else floor
        if ascension == "compare":
            levels = (0, 20)
        elif ascension == "all":
            levels = ("pooled",)
        else:
            levels = (ascension,)
        if not provider.has_patch_context:
            levels = ("pooled",)
            floor_filter = None

        tables = {}
        card_names = set()
        for level in levels:
            data = provider.get_comparison_per_patch(
                pool,
                group,
                None if _normalize_level(level) == "pooled" else level,
                floor_filter,
            )
            tables[level] = data
            card_names.update(data["card"].str.removesuffix("+1").unique())

        figure = patch_vector_figure(
            tables,
            sorted(card_names),
            from_patch,
            to_patch,
            upgrade,
            card
        )
        ascension_label = (
            "Ascensions 0 and 20 pooled"
            if ascension == "all"
            else f"Ascension {ascension}"
            if ascension != "compare"
            else "Ascensions 0 and 20 separate"
        )

        
        floor_label = "all floors" if floor == "all" else f"floors {floor}"
        status = f"{BUILD_GROUPS[group]} · {ascension_label} · {floor_label} · {from_patch} → {to_patch}"
        return figure, status
