"""Stage 4: inspect schema discovery and execute real MCP stdio calls.

The services are real subprocesses; their default business data is simulated.
"""
import argparse
import asyncio
import json
import tempfile
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from app.config import Settings
from app.gateway import Gateway, Turn, current_turn


async def main(args):
    with tempfile.TemporaryDirectory(prefix="travel-lesson-") as folder:
        cfg = replace(Settings.load(), mode="live" if args.live else "demo", data_dir=Path(folder))
        if args.live and not cfg.amap_key:
            raise SystemExit("--live requires AMAP_API_KEY and may incur API charges.")
        async with Gateway(cfg) as gateway:
            for tool in gateway.tools:
                print(json.dumps({"name": tool.name, "arguments": tool.args}, ensure_ascii=False, indent=2))
            turn = Turn(str(uuid4()), cfg.max_tool_calls)
            token = current_turn.set(turn)
            try:
                place = await gateway.invoke("geocode", {"address": "北京"})
                candidates = place.get("data", {}).get("candidates", [])
                if len(candidates) != 1:
                    raise SystemExit("Place resolution failed or is ambiguous.")
                weather = await gateway.invoke("query_weather", {"adcode": candidates[0]["adcode"], "kind": "current"})
                print(json.dumps({"weather": weather, "traces": turn.traces, "real_apis": args.live}, ensure_ascii=False, indent=2))
                if not weather.get("ok"):
                    raise SystemExit(1)
            finally:
                current_turn.reset(token)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    asyncio.run(main(parser.parse_args()))
