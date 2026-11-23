"""Run the desktop agent on its own: `python -m aub_routine.companion`."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging

from ..config import data_dir
from ..config import APP_NAME
from .security import format_fingerprint
from .server import CompanionServer


async def _serve(server: CompanionServer, port: int) -> None:
    await server.start()
    pairing = server.new_pairing()

    print()
    print(f"  {APP_NAME} — phone companion")
    print(f"  Listening on 0.0.0.0:{port}")
    print(f"  Pairing code: {pairing['code']}   (valid 3 minutes)")
    print(f"  Fingerprint : {format_fingerprint(pairing['fingerprint'])}")
    print(f"  Pairing URI : {pairing['uri']}")
    print("  Press Ctrl+C to stop.")
    print()
    await asyncio.Event().wait()


def main() -> int:
    parser = argparse.ArgumentParser(description="AUB Companion desktop agent")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-clipboard", action="store_true",
                        help="do not mirror the Windows clipboard")
    arguments = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    server = CompanionServer(
        data_dir(), host=arguments.host, port=arguments.port,
        watch_clipboard=not arguments.no_clipboard,
        on_status=lambda message: print(f"  {message}"),
        on_notification=lambda record: print(
            f"  notification from {record['package'] or 'unknown app'}"
        ),
    )

    async def runner() -> None:
        await _serve(server, arguments.port)

    try:
        asyncio.run(runner())
    except KeyboardInterrupt:
        print("  Stopped.")
    finally:
        with contextlib.suppress(Exception):
            asyncio.run(server.stop())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
