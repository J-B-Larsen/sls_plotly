"""Plotly figures for the card-data explorer."""

import numpy as np
import plotly.graph_objects as go

from sls_plotly.comparison import MIN_OBSERVATIONS
from sls_plotly.pair_context import progression_label


COLORS = {
    "ironclad": "#EE6677",
    "silent": "#228833",
    "defect": "#66CCEE",
    "watcher": "#AA3377",
    "colorless": "#BBBBBB",
}

POOL_ORDER = ["ironclad", "silent", "defect", "watcher", "colorless"]
EXCLUDED_POOLS = {"curse"}
HORIZON_BINS = 40
HORIZON_BANDS = 3
HORIZON_BAND_OPACITIES = (0.30, 0.55, 0.82)
HORIZON_STRIP_SIZE = 0.72
HORIZON_BASELINE_OFFSET = 0.10
WIN_RATE_MAX = 0.60


def _visible_card_data(card_data):
    """Return cards that belong in the scatter and horizon marginals."""
    rarity = card_data["rarity"].astype("string").str.casefold()
    visible = ~card_data["color"].isin(EXCLUDED_POOLS) & rarity.ne("basic")
    return card_data.loc[visible].copy()


def _pool_order(card_data):
    """Return a stable card-pool order containing only pools in the data."""
    present = card_data["color"].dropna().unique().tolist()
    ordered = [pool for pool in POOL_ORDER if pool in present]
    return ordered + sorted(pool for pool in present if pool not in ordered)


def _rgba(hex_color, opacity):
    """Convert a hex colour to an rgba string usable by Plotly."""
    value = hex_color.lstrip("#")
    red, green, blue = (int(value[index:index + 2], 16) for index in (0, 2, 4))
    return f"rgba({red},{green},{blue},{opacity})"


def _step_coordinates(edges, values):
    """Return stepwise coordinates for one histogram series."""
    return np.repeat(edges, 2)[1:-1], np.repeat(values, 2)


def _horizon_data(card_data, selected_cards=None):
    """Return visible cards and the pools used by a horizon marginal."""
    visible_cards = _visible_card_data(card_data)
    pools = _pool_order(visible_cards)

    selected_names = set(selected_cards or [])
    if selected_names:
        visible_cards = visible_cards.loc[visible_cards["name"].isin(selected_names)]

    return visible_cards, pools


def _horizon_counts(card_data, pools, field):
    """Histogram one rate field for every pool on a shared 0–1 axis."""
    edges = np.linspace(0.0, 1.0, HORIZON_BINS + 1)
    counts = {
        pool: np.histogram(
            card_data.loc[card_data["color"].eq(pool), field].dropna(),
            bins=edges,
        )[0]
        for pool in pools
    }
    maximum = max((int(values.max()) for values in counts.values()), default=0)
    return edges, counts, maximum


def _horizon_polygon(edges, folded, baseline, *, horizontal):
    """Return the filled polygon for one folded horizon band."""
    value_steps, height_steps = _step_coordinates(edges, folded)
    baseline_steps = np.full(height_steps.shape, baseline)

    if horizontal:
        x = np.concatenate([value_steps, value_steps[::-1]])
        y = np.concatenate(
            [
                baseline + height_steps * HORIZON_STRIP_SIZE,
                baseline_steps[::-1],
            ]
        )
    else:
        x = np.concatenate(
            [
                baseline + height_steps * HORIZON_STRIP_SIZE,
                baseline_steps[::-1],
            ]
        )
        y = np.concatenate([value_steps, value_steps[::-1]])

    return x, y


def _hidden_axis(axis_range):
    """Return the common styling for an unlabeled horizon axis."""
    return dict(
        range=axis_range,
        showticklabels=False,
        ticks="",
        showgrid=False,
        zeroline=False,
        fixedrange=True,
    )


def _horizon_layout(pool_count, *, horizontal, value_max):
    """Build the orientation-specific Plotly layout for a horizon marginal."""
    value_axis = _hidden_axis([0, value_max])
    pool_axis = _hidden_axis([0, pool_count])

    if horizontal:
        margin = dict(l=72, r=24, t=0, b=0)
        xaxis, yaxis = value_axis, pool_axis
    else:
        margin = dict(l=0, r=0, t=20, b=82)
        xaxis, yaxis = pool_axis, value_axis

    return dict(
        autosize=True,
        margin=margin,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=xaxis,
        yaxis=yaxis,
    )


def _build_horizon(
    card_data,
    selected_cards,
    *,
    field,
    label,
    horizontal,
    value_max,
):
    """Build one folded horizon marginal for a scatterplot rate field."""
    horizon_data, pools = _horizon_data(card_data, selected_cards)
    edges, counts_by_pool, maximum = _horizon_counts(horizon_data, pools, field)
    band_width = maximum / HORIZON_BANDS if maximum else 1.0
    centers = (edges[:-1] + edges[1:]) / 2

    figure = go.Figure()
    for pool_index, pool in enumerate(pools):
        pool_slot = len(pools) - pool_index - 1 if horizontal else pool_index
        baseline = pool_slot + HORIZON_BASELINE_OFFSET
        counts = counts_by_pool[pool]
        color = COLORS.get(pool, "#777777")

        for band, opacity in enumerate(HORIZON_BAND_OPACITIES):
            folded = np.clip(
                (counts - band * band_width) / band_width,
                0.0,
                1.0,
            )
            x, y = _horizon_polygon(
                edges,
                folded,
                baseline,
                horizontal=horizontal,
            )
            figure.add_trace(
                go.Scatter(
                    x=x,
                    y=y,
                    mode="lines",
                    line=dict(width=0),
                    fill="toself",
                    fillcolor=_rgba(color, opacity),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )

        hover_position = baseline + HORIZON_STRIP_SIZE / 2
        hover_x = centers if horizontal else np.full(centers.shape, hover_position)
        hover_y = np.full(centers.shape, hover_position) if horizontal else centers
        figure.add_trace(
            go.Scatter(
                x=hover_x,
                y=hover_y,
                mode="markers",
                marker=dict(size=12, opacity=0),
                customdata=np.column_stack([edges[:-1], edges[1:], counts]),
                hovertemplate=(
                    f"{pool.title()}<br>"
                    f"{label} bin: %{{customdata[0]:.1%}}–"
                    "%{customdata[1]:.1%}<br>"
                    "Cards in bin: %{customdata[2]:,}<extra></extra>"
                ),
                showlegend=False,
            )
        )

    figure.update_layout(
        **_horizon_layout(
            len(pools),
            horizontal=horizontal,
            value_max=value_max,
        )
    )
    return figure


def pickrate_horizon(card_data, selected_cards=None):
    """Build the horizontal pick-rate horizon marginal."""
    return _build_horizon(
        card_data,
        selected_cards,
        field="pickrate",
        label="Pick rate",
        horizontal=True,
        value_max=1.0,
    )


def winrate_horizon(card_data, selected_cards=None):
    """Build the vertical win-rate horizon marginal."""
    return _build_horizon(
        card_data,
        selected_cards,
        field="winrate",
        label="Win rate",
        horizontal=False,
        value_max=WIN_RATE_MAX,
    )


def _scatter_trace(pool, pool_data, character, selected_card):
    """Build the scatter trace for one card pool."""
    highlighted = pool_data["color"].eq(character)
    upgraded = pool_data["name"].str.endswith("+1")
    names = pool_data["name"]

    customdata = np.column_stack(
        [
            highlighted,
            upgraded,
            names,
            pool_data["rarity"],
            pool_data["total_offers"],
            pool_data["total_picks"],
        ]
    )
    is_selected = names.eq(selected_card)

    return go.Scatter(
        x=pool_data["pickrate"],
        y=pool_data["winrate"],
        mode="markers",
        name=pool.title(),
        marker=dict(
            color=COLORS.get(pool, "#777777"),
            size=[10.0 if value else 7.0 for value in highlighted],
            symbol=["triangle-up" if value else "circle" for value in upgraded],
            line=dict(
                width=[3 if value else 0 for value in is_selected],
                color=[
                    "black" if value else "rgba(0,0,0,0)"
                    for value in is_selected
                ],
            ),
        ),
        customdata=customdata,
        hovertemplate=(
            "<b>%{customdata[2]}</b><br>"
            "Rarity: %{customdata[3]}<br>"
            "Pick rate: %{x:.1%}<br>"
            "Win rate: %{y:.1%}<br>"
            "Offers: %{customdata[4]:,.0f}<br>"
            "Picks: %{customdata[5]:,.0f}<extra></extra>"
        ),
    )


def winrate(card_data, character, card_select=None):
    """Build the card pick-rate versus win-rate scatterplot."""
    plot_data = _visible_card_data(card_data)
    figure = go.Figure()

    for pool in _pool_order(plot_data):
        pool_data = plot_data.loc[plot_data["color"].eq(pool)]
        if not pool_data.empty:
            figure.add_trace(_scatter_trace(pool, pool_data, character, card_select))

    selected = plot_data.loc[plot_data["name"].eq(card_select)]
    if card_select and not selected.empty:
        row = selected.iloc[0]
        figure.add_annotation(
            x=row["pickrate"],
            y=row["winrate"],
            text=card_select,
            showarrow=True,
            arrowhead=2,
            ax=20,
            ay=-20,
        )

    figure.update_layout(
        legend_title="Card Color",
        autosize=True,
        uirevision="card-explorer-scatter",
        selectionrevision="card-explorer-scatter-selection",
        dragmode="lasso",
        margin=dict(l=72, r=24, t=20, b=82),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.08,
            xanchor="center",
            x=0.50,
        ),
        xaxis=dict(
            range=[0, 1],
            tickformat=".0%",
            title="Pick Rate",
        ),
        yaxis=dict(
            range=[0, WIN_RATE_MAX],
            tickformat=".0%",
            title="Win Rate",
        ),
    )
    return figure


def _empty_context_figure(message):
    figure = go.Figure()
    figure.update_layout(
        title="Pick rate by progression and HP",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        margin=dict(l=40, r=30, t=70, b=40),
        annotations=[
            dict(
                text=message,
                x=0.5,
                y=0.5,
                xref="paper",
                yref="paper",
                showarrow=False,
                font=dict(color="#637282"),
            )
        ],
    )
    return figure


def _trim_card_context_hp(context):
    """Keep HP through 100, extending only to higher visible heatmap buckets."""
    visible_high_hp = context[
        (context["last_hp"] > 100)
        & (context["offered"] >= MIN_OBSERVATIONS)
    ]
    max_hp = int(visible_high_hp["last_hp"].max()) if not visible_high_hp.empty else 100
    return context.loc[context["last_hp"] <= max_hp].copy()


def _context_arrays(context):
    """Convert context rows into progression × HP matrices."""
    segment_count = int(context["segment"].max()) + 1
    bucket_count = int(context["bucket"].max()) + 1
    shape = (segment_count, bucket_count)

    rates = np.full(shape, np.nan, dtype=float)
    offers = np.zeros(shape, dtype=np.uint64)
    picks = np.zeros(shape, dtype=np.uint64)

    for row in context.itertuples(index=False):
        offers[row.segment, row.bucket] = row.offered
        picks[row.segment, row.bucket] = row.picked
        if row.offered >= MIN_OBSERVATIONS:
            rates[row.segment, row.bucket] = row.pickrate

    return rates, offers, picks


def _context_labels(context):
    """Return ordered progression and HP labels for the context grid."""
    progression_rows = context.drop_duplicates("segment").sort_values("segment")
    progression = [
        progression_label(row.segment, row.first_floor, row.last_floor)
        for row in progression_rows.itertuples(index=False)
    ]

    hp_rows = context.drop_duplicates("bucket").sort_values("bucket")
    hp_labels = [
        f"{int(row.first_hp)}–{int(row.last_hp)}"
        for row in hp_rows.itertuples(index=False)
    ]
    return progression, hp_labels


def _context_customdata(offers, picks, progression, hp_labels):
    """Build hover metadata matching the progression × HP matrix."""
    customdata = np.empty((*offers.shape, 4), dtype=object)
    customdata[:, :, 0] = offers
    customdata[:, :, 1] = picks
    customdata[:, :, 2] = np.asarray(progression, dtype=object)[:, None]
    customdata[:, :, 3] = np.asarray(hp_labels, dtype=object)[None, :]
    return customdata


def _heatmap_selection_trace(segment_count, bucket_count):
    """Add invisible cell points so Plotly can box-select heatmap cells."""
    cells = [
        [segment, bucket]
        for segment in range(segment_count)
        for bucket in range(bucket_count)
    ]
    return go.Scatter(
        x=[segment for segment, _bucket in cells],
        y=[bucket for _segment, bucket in cells],
        mode="markers",
        marker=dict(size=3, opacity=0.01),
        customdata=cells,
        hoverinfo="skip",
        showlegend=False,
    )


def _hp_tick_values(bucket_count):
    """Choose roughly ten HP-axis labels while always showing the last bucket."""
    tick_step = max(1, bucket_count // 10)
    ticks = list(range(0, bucket_count, tick_step))
    last_bucket = bucket_count - 1
    if last_bucket not in ticks:
        ticks.append(last_bucket)
    return ticks


def _add_context_selection(figure, context_selection, bucket_count):
    """Outline the currently selected progression/HP region, if any."""
    if not context_selection:
        return

    selected_segments = context_selection.get("act_segments") or []
    selected_hp = [
        bucket
        for bucket in (context_selection.get("hp_buckets") or [])
        if 0 <= bucket < bucket_count
    ]
    if not selected_segments or not selected_hp:
        return

    figure.add_shape(
        type="rect",
        x0=min(selected_segments) - 0.5,
        x1=max(selected_segments) + 0.5,
        y0=min(selected_hp) - 0.5,
        y1=max(selected_hp) + 0.5,
        line=dict(color="#17212b", width=2),
        fillcolor="rgba(0,0,0,0)",
    )


def card_context_heatmap(context, card, context_selection=None):
    """Build the selected card's progression × HP pick-rate heatmap."""
    if not card:
        return _empty_context_figure("Select or click a card to inspect its context.")
    if context.empty:
        return _empty_context_figure("Context data is unavailable for this data source.")

    context = _trim_card_context_hp(context)
    rates, offers, picks = _context_arrays(context)
    segment_count, bucket_count = rates.shape
    progression, hp_labels = _context_labels(context)
    customdata = _context_customdata(offers, picks, progression, hp_labels)

    figure = go.Figure(
        go.Heatmap(
            z=rates.T,
            x=list(range(segment_count)),
            y=list(range(bucket_count)),
            customdata=np.transpose(customdata, (1, 0, 2)),
            colorscale="Blues",
            colorbar=dict(title="Pick rate", tickformat=".0%"),
            hovertemplate=(
                "Progression: %{customdata[2]}<br>"
                "HP: %{customdata[3]}<br>"
                "Pick rate: %{z:.1%}<br>"
                "Picked: %{customdata[1]:,}<br>"
                "Offered: %{customdata[0]:,}<extra></extra>"
            ),
            hoverongaps=False,
        )
    )
    figure.add_trace(_heatmap_selection_trace(segment_count, bucket_count))
    _add_context_selection(figure, context_selection, bucket_count)

    hp_tick_values = _hp_tick_values(bucket_count)
    figure.update_layout(
        title={
            "text": f"Pick rate by progression and HP<br><sup>{card}</sup>",
            "x": 0.02,
            "xanchor": "left",
        },
        dragmode="select",
        margin=dict(l=72, r=28, t=75, b=80),
        xaxis=dict(
            title="Run progression",
            tickmode="array",
            tickvals=list(range(segment_count)),
            ticktext=progression,
            tickangle=-35,
            fixedrange=False,
        ),
        yaxis=dict(
            title="Current HP",
            tickmode="array",
            tickvals=hp_tick_values,
            ticktext=[hp_labels[index] for index in hp_tick_values],
            fixedrange=False,
        ),
    )
    return figure
