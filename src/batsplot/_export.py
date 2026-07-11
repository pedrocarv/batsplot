"""Internal entry point used by the isolated Tecplot reader."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from batsplot.cache import save_dataset
from batsplot.config import Config
from batsplot.readers.pytecplot import PyTecplotBackend


def main() -> None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--zone-json", required=True)
    parser.add_argument("--variables-json", required=True)
    parser.add_argument("--config-json", required=True)
    parser.add_argument("--section")
    parser.add_argument("--no-connectivity", action="store_true")
    arguments = parser.parse_args()

    config = Config.from_mapping(json.loads(arguments.config_json))
    dataset = PyTecplotBackend().read(
        Path(arguments.input),
        zone=json.loads(arguments.zone_json),
        variables=json.loads(arguments.variables_json),
        include_connectivity=not arguments.no_connectivity,
        config=config,
        section=arguments.section,
    )
    save_dataset(dataset, arguments.output)


if __name__ == "__main__":
    main()
