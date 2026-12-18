"""Run with python examples/worker.py."""
import asyncio

import beutilogs


async def run():
    for payload in ["1", "malformed", "3"]:
        try:
            await asyncio.sleep(0)
            print(int(payload))
        except ValueError as exc:
            await asyncio.to_thread(beutilogs.log, exc, "beutilogs.jsonl", console=False)


if __name__ == "__main__":
    asyncio.run(run())
