import argparse
import os
import sys

from hiker_runner import load_env, log_run, run_hiker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Hiker POC: scenic loop route planner using smolagents + DeepSeek",
    )
    parser.add_argument("--target", help="Target summit/area")
    parser.add_argument("--distance-km", type=float, help="Max distance in km")
    parser.add_argument("--ascent-m", type=int, help="Max ascent in meters")
    parser.add_argument("--terrain", help="Terrain constraints")
    parser.add_argument("--time-hours", type=float, help="Max time in hours")
    parser.add_argument("--fitness", help="Fitness level")
    parser.add_argument("--gear", help="Gear details")
    parser.add_argument("--date", help="Date (YYYY-MM-DD)")
    parser.add_argument("--api-key", help="DeepSeek API key (overrides env)")
    parser.add_argument("--print-prompt", action="store_true", help="Print prompt and exit")
    return parser.parse_args()




def main() -> int:
    args = parse_args()
    load_env()

    data = {
        "target": args.target,
        "distance_km": args.distance_km,
        "ascent_m": args.ascent_m,
        "terrain": args.terrain,
        "time_hours": args.time_hours,
        "fitness": args.fitness,
        "gear": args.gear,
        "date": args.date,
    }



    if args.print_prompt:
        payload = run_hiker({**data, "api_key": args.api_key})
        print(payload["prompt"])
        return 0

    try:
        payload = run_hiker({**data, "api_key": args.api_key})
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    log_run({"source": "cli", **payload})
    print(payload["result"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
