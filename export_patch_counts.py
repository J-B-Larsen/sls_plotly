"""Export the patch counts used by the Balance over time tab."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sls_plotly.data_provider import FullDatasetProvider


def export_patch_counts(archive, output):
    with TemporaryDirectory() as directory, ZipFile(archive) as files:
        folder = "card-decision-aggregates"
        files.extract(f"{folder}/metadata.json", directory)
        for pool in ("colored", "colorless"):
            for stat in ("offered", "picked", "picked_win"):
                files.extract(f"{folder}/{pool}_{stat}.npy", directory)

        provider = FullDatasetProvider(Path(directory) / folder)
        tables = []
        with provider.store:
            for ascension in provider.store.ascensions:
                for floor in range(len(provider.store.act_segments)):
                    for character in [*provider.characters, "colorless"]:
                        rows = provider.get_comparison_per_patch(character, "all", ascension, floor)
                        tables.append(rows.assign(character=character, ascension=ascension, floor=floor))
                    provider.patch_cache.clear()

    columns = ["character", "card", "patch", "ascension", "floor",
               "total_offers", "total_picks", "picked_wins"]
    with TemporaryDirectory(dir=output.parent) as directory:
        result = Path(directory) / output.name
        pd.concat(tables).to_csv(result, columns=columns, index=False,
                                 compression={"method": "gzip", "mtime": 0})
        result.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    export_patch_counts(args.archive, Path(__file__).with_name("patch_counts.csv.gz"))
