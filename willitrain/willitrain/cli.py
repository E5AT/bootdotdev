"""Command line entry point."""

import argparse
import json
import os
import sys
import traceback
from dataclasses import asdict
from typing import List, Optional

from . import __version__
from .decision import decide
from .render import render
from .weather import WeatherError, fetch, geocode


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="willitrain", description="Will it rain in the next few hours?")
    parser.add_argument("city", nargs="+", help="city name; quote names with a country hint")
    parser.add_argument("--threshold", type=float, default=40, help="rain probability threshold (default: 40)")
    parser.add_argument("--hours", type=int, default=12, help="forecast window, 1–24 (default: 12)")
    parser.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    parser.add_argument("--units", choices=("mm", "in"), default="mm", help="precipitation units")
    parser.add_argument("--json", action="store_true", dest="as_json", help="output analysis as JSON")
    parser.add_argument("--version", action="version", version=f"willitrain {__version__}")
    parser.add_argument("--24h", action="store_true", help="use 24-hour labels")
    parser.add_argument("--debug", action="store_true", help=argparse.SUPPRESS)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Run the willitrain command and return its process exit code."""
    parser = _parser()
    args = parser.parse_args(argv)
    city = " ".join(args.city)
    if not city.strip() or not city.split(",", 1)[0].strip():
        print("Error: enter a city name.", file=sys.stderr)
        return 1
    if not 1 <= args.hours <= 24 or not 0 <= args.threshold <= 100:
        print("Error: hours must be 1–24 and threshold must be 0–100.", file=sys.stderr)
        return 1
    try:
        location = geocode(city)
        probabilities, volumes, times, gaps, shortfall = fetch(location, args.hours)
        analysis = decide(probabilities, volumes, args.threshold)
        if args.as_json:
            output = asdict(analysis)
            output.update({"location": asdict(location), "times": times, "probabilities": probabilities,
                           "precipitation_mm": volumes, "data_gaps": gaps, "hours_missing": shortfall})
            print(json.dumps(output, ensure_ascii=False, indent=2))
        else:
            enabled = not args.no_color and "NO_COLOR" not in os.environ and sys.stdout.isatty()
            print(render(analysis, probabilities, volumes, times, location, args.threshold, args.units, enabled, gaps, args.__dict__["24h"], shortfall))
        return 0
    except WeatherError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2 if "not found" not in str(exc).lower() else 1
    except Exception as exc:
        if args.debug:
            traceback.print_exc()
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
