"""Two-dimensional card change vectors between two recorded patches."""

from html import escape

import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, dcc
from plotly.subplots import make_subplots

from sls_plotly import constants
from sls_plotly.balance_patches import BUILD_GROUPS, empty_chart


def _patch_vector_graph(figure):
    return dcc.Graph(
        figure=figure,
        responsive=True,
        config={"displayModeBar": True, "scrollZoom": False},
        style={"height": "650px"},
    )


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


def patch_vector_figure(tables, card_names, from_patch, to_patch, upgrade, card=None, pool=None):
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

    levels = list(dict.fromkeys(_normalize_level(level) for level in tables))
    compare_levels = 0 in levels and 20 in levels
    plot_levels = [0, 20] if compare_levels else levels
    limit = max(
        1,
        *(abs(float(value)) for value in (
            changes["pick_change"].to_numpy().tolist()
            + changes["win_change"].to_numpy().tolist()
        )),
    ) * 1.15

    figure = make_subplots(
        rows=len(plot_levels),
        cols=1,
        subplot_titles=(
            ["Ascension 0", "Ascension 20"] if compare_levels else None
        ),
        shared_xaxes=compare_levels,
        vertical_spacing=0.12 if compare_levels else 0,
    )
    colors = {0: "#000000", 20: "#000000","star": "#FFD700", "pooled": "#4477AA"}
    colorscale = constants.colors_dict[pool] if pool in constants.colors_dict else "#4477AA"
    
    



    for panel_row, normalized_level in enumerate(plot_levels, start=1):
        level_rows = changes[changes["level"] == normalized_level]
        if level_rows.empty:
            continue
        largest = level_rows.nlargest(10, "vector_length")
        plotted_rows = level_rows.loc[largest.index]
        label = (
            "Ascension 0"
            if normalized_level == 0
            else "Ascension 20"
            if normalized_level == 20
            else "Ascensions 0 + 20 pooled"
        )
        figure.add_trace(go.Histogram2dContour(
            x=level_rows["pick_change"],
            y=level_rows["win_change"],
            xbins=dict(start=-limit, end=limit, size=2 * limit / 12),
            ybins=dict(start=-limit, end=limit, size=2 * limit / 12),
            ncontours=10,
            contours=dict(coloring="fill", showlines=False),
            colorscale=colorscale,
            showscale=panel_row == 1,
            colorbar=dict(title="Card density"),
            name=f"{label} change distribution",
            showlegend=False,
            hovertemplate=(
                "Pick-rate change: %{x:+.2f} pp"
                "<br>Win-rate change: %{y:+.2f} pp"
                "<br>Cards: %{z}<extra></extra>"
            ),
        ), row=panel_row, col=1)

        customdata = plotted_rows[["card"]].to_numpy()
        figure.add_trace(go.Scatter(
            x=plotted_rows["pick_change"],
            y=plotted_rows["win_change"],
            mode="markers",
            name=label,
            text=[escape(name) for name in plotted_rows["card"]],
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
            showlegend=not compare_levels or panel_row == 1,
        ), row=panel_row, col=1)

        for row in plotted_rows.itertuples(index=False):
            axis_suffix = "" if panel_row == 1 else str(panel_row)
            axis_ref = f"x{axis_suffix}"
            value_axis_ref = f"y{axis_suffix}"
            figure.add_annotation(
                x=row.pick_change,
                y=row.win_change,
                ax=0,
                ay=0,
                xref=axis_ref,
                yref=value_axis_ref,
                axref=axis_ref,
                ayref=value_axis_ref,
                showarrow=True,
                arrowhead=2,
                arrowsize=0.75,
                arrowwidth=1,
                opacity=0.38,
                arrowcolor=colors.get(normalized_level, "#4477AA"),
            )

        selected_rows = level_rows[level_rows["card"] == card]
        if not selected_rows.empty:
            card_row = selected_rows.iloc[0]
            figure.add_trace(go.Scatter(
                x=[card_row["pick_change"]],
                y=[card_row["win_change"]],
                mode="markers+text",
                marker=dict(
                    color=colors["star"],
                    line=dict(width=2, color="DarkSlateGrey"),
                    size=20,
                    symbol="star",
                ),
                text=[card_row["card"]],
                textposition="top right",
                showlegend=False,
                hovertemplate=(
                    "<b>%{text}</b><br>"
                    "Pick-rate change: %{x:+.2f} pp"
                    "<br>Win-rate change: %{y:+.2f} pp"
                    "<extra>" + escape(label) + "</extra>"
                ),
            ), row=panel_row, col=1)

    if compare_levels:
        figure.add_trace(go.Scatter(
            x=[],
            y=[],
            mode="markers",
            name="Ascension 20",
            marker=dict(color=colors[20], size=11),
            showlegend=True,
            hoverinfo="skip",
        ), row=2, col=1)

    figure.update_layout(
        template="plotly_white",
        height=1300 if compare_levels else 650,
        margin=dict(l=70, r=40, t=70 if compare_levels else 55, b=100),
        title=dict(
            text=f"{from_patch} <b>→</b> {to_patch}",
            x=0.02,
            xanchor="left",
        ),
        legend=dict(
            orientation="h",
            x=0.5,
            xanchor="center",
            y=-0.12,
            yanchor="top",
        ),
    )
    for panel_row in range(1, len(plot_levels) + 1):
        axis_suffix = "" if panel_row == 1 else str(panel_row)
        figure.update_xaxes(
            title="Change in pick rate ",
            zeroline=False,
            gridcolor="#dfe5e8",
            constrain="domain",
            row=panel_row,
            col=1,
        )
        figure.update_yaxes(
            title="Change in win rate among picks",
 
            zeroline=False,
            gridcolor="#dfe5e8",
            scaleanchor=f"x{axis_suffix}",
            scaleratio=1,
            row=panel_row,
            col=1,
        )
        figure.add_vline(
            x=0,
            line=dict(color="#697782", width=1.5),
            layer="above",
            row=panel_row,
            col=1,
        )
        figure.add_hline(
            y=0,
            line=dict(color="#697782", width=1.5),
            layer="above",
            row=panel_row,
            col=1,
        )

    return figure


def register_patch_vector_callbacks(app, provider):
    """Register the patch vector against the balance tab's shared controls."""

    @app.callback(
        Output("patch-vector", "children"),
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
            return _patch_vector_graph(figure), "Select a version range to compare."
        start, end = sorted(
            max(0, min(int(index), len(builds) - 1))
            for index in version_range[:2]
        )
        from_patch, to_patch = builds[start], builds[end]
        if from_patch == to_patch:
            figure = empty_chart("Choose two different patches.")
            return _patch_vector_graph(figure), "Select a version range spanning two different patches."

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

  
        
        if ascension == "compare" and provider.has_patch_context:
            figures = [
                patch_vector_figure(
                    {level: tables[level]},
                    sorted(card_names),
                    from_patch,
                    to_patch,
                    upgrade,
                    card,
                    pool 
                )
                for level in levels
            ]
            limits = [
                abs(float(value))
                for figure in figures
                for axis in (figure.layout.xaxis, figure.layout.yaxis)
                if axis is not None and axis.range is not None
                for value in axis.range
            ]
            if limits:
                shared_limit = max(limits)
                for figure in figures:
                    figure.update_xaxes(range=[-shared_limit, shared_limit])
                    figure.update_yaxes(range=[-shared_limit, shared_limit])
            graphs = [_patch_vector_graph(figure) for figure in figures]
        else:
            figure = patch_vector_figure(
                tables,
                sorted(card_names),
                from_patch,
                to_patch,
                upgrade,
                card,
                pool
            )
            graphs = _patch_vector_graph(figure)
        ascension_label = (
            "Ascensions 0 and 20 pooled"
            if ascension == "all"
            else f"Ascension {ascension}"
            if ascension != "compare"
            else "Ascensions 0 and 20 separate"
        )

        
        floor_label = "all floors" if floor == "all" else f"floors {floor}"
        status = f"{BUILD_GROUPS[group]} · {ascension_label} · {floor_label} · {from_patch} → {to_patch}"
        return graphs, status
