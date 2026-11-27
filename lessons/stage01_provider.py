"""Stage 1: query ordinary business functions before introducing an Agent.

Run: python -m lessons.stage01_provider
Explicit real API opt-in: python -m lessons.stage01_provider --live
"""
import argparse
import asyncio
import json
from dataclasses import replace

from app.config import Settings, now
from app.provider import Amap


async def main(args):
    cfg = replace(Settings.load(), mode="live" if args.live else "demo")
    if args.live and not cfg.amap_key:
        raise SystemExit("--live requires AMAP_API_KEY; API requests may incur charges.")
    provider = Amap(cfg)
    place = await provider.geocode(args.address)
    print(json.dumps({"place": place}, ensure_ascii=False, indent=2))
    candidates = place.get("data", {}).get("candidates", [])
    if len(candidates) != 1:
        print("Stop: confirm one candidate before requesting dependent data.")
        return
    weather = await provider.weather(candidates[0]["adcode"], "current")
    print(json.dumps({"weather": weather, "application_time": now()}, ensure_ascii=False, indent=2))
    if not args.live:
        print("DEMO: no real model or Amap request was made.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", default="北京")
    parser.add_argument("--live", action="store_true")
    asyncio.run(main(parser.parse_args()))
