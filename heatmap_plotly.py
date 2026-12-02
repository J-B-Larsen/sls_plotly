"""Dash application entry point."""

import argparse
import sys
from pathlib import Path

from dash import Dash

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sls_plotly.balance_callbacks import register_balance_callbacks
from sls_plotly.card_explorer_callbacks import register_card_explorer_callbacks
from sls_plotly.data_provider import create_data_provider
from sls_plotly.heatmap_callbacks import register_heatmap_callbacks
from sls_plotly.layout import create_layout
from sls_plotly.patch_vector_callbacks import register_patch_vector_callbacks


def parse_args():
    """Parse and validate command-line data-source options."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--datasource",
        choices=["smalldataset", "fulldataset", "remotedataset"],
        default="smalldataset",
    )
    parser.add_argument("--location")
    args = parser.parse_args()

    if args.datasource == "smalldataset" and args.location is not None:
        parser.error("--location is not used with smalldataset")
    if args.datasource != "smalldataset" and not args.location:
        parser.error("--location is required for this datasource")
    return args


def create_app(provider):
    """Create the Dash app and register callbacks for each visualization tab."""
    card_database, rarity_order, card_data, patch_notes = provider.get_card_data()
    card_data = card_data.copy()
    card_data["color"] = card_data["color"].str.replace("+1", "", regex=False)

    app = Dash(__name__)
    app.layout = create_layout(
        card_data, provider.get_context_config(), provider.has_patch_context
    )

    register_heatmap_callbacks(
        app,
        provider,
        card_database,
        rarity_order,
    )
    register_card_explorer_callbacks(app, provider, card_data)
    register_balance_callbacks(app, provider, card_data, patch_notes)
    register_patch_vector_callbacks(app, provider)
    return app


def _default_app():
    """Create the import-time app used outside the command-line entry point."""
    return create_app(create_data_provider("smalldataset"))


if __name__ == "__main__":
    arguments = parse_args()
    app = create_app(create_data_provider(arguments.datasource, arguments.location))
    app.run(debug=True)
else:
    app = _default_app()
