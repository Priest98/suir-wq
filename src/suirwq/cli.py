"""Command line: suirwq fetch | run | load-db."""
from __future__ import annotations

import argparse
import json
import os

from .config import load_settings


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="suirwq", description=__doc__)
    p.add_argument("--config", default=None)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch", help="download EPA WFD layers for the catchment into data/raw")
    r = sub.add_parser("run", help="build indicators, statistics and exports")
    r.add_argument("--skip-sentinel", action="store_true")
    d = sub.add_parser("load-db", help="load processed outputs into PostGIS")
    d.add_argument("--url", default=os.environ.get("DATABASE_URL"))
    args = p.parse_args(argv)
    settings = load_settings(args.config)

    if args.cmd == "fetch":
        from .epa import fetch_all
        for name, path in fetch_all(settings.waterbody_prefix, settings.raw_dir).items():
            print(f"{name}: {path}")
    elif args.cmd == "run":
        from .pipeline import run
        results = run(settings, skip_sentinel=args.skip_sentinel)
        print(json.dumps(results["summary"], indent=2))
    elif args.cmd == "load-db":
        from .db import load
        if not args.url:
            p.error("set --url or DATABASE_URL")
        load(settings, args.url)


if __name__ == "__main__":
    main()
