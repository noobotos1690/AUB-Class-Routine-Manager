"""Interactive desktop agent for device walkthroughs.

Writes one JSON event per line to stdout. Commands are appended to
``tools/.harness/commands.jsonl``:

    pair | clip <text> | clipread | url <url> | reply <key> <text> | file <path> | state | quit

Pairing details are also written to ``tools/.harness/pairing.json`` so a test driver can read
the code without parsing terminal output.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aub_routine.companion.bridge import read_clipboard_text, write_clipboard_text
from aub_routine.companion.server import CompanionServer

ROOT = Path(__file__).resolve().parent / ".harness"
ROOT.mkdir(parents=True, exist_ok=True)
COMMANDS = ROOT / "commands.jsonl"
PAIRING = ROOT / "pairing.json"


def emit(tag: str, payload: dict) -> None:
    print(tag, json.dumps(payload, ensure_ascii=False), flush=True)


async def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    server = CompanionServer(
        ROOT / "data",
        host="0.0.0.0",
        port=port,
        watch_clipboard=True,
        on_status=lambda message: emit("EVENT", {"status": message}),
        on_notification=lambda record: emit(
            "EVENT",
            {
                "notification": {
                    "key": record["key"],
                    "package": record["package"],
                    "title": record["title"],
                    "has_reply": record["has_reply"],
                }
            },
        ),
    )
    await server.start()
    emit("LISTEN", {"port": server.port, "fingerprint": server.fingerprint})

    COMMANDS.touch(exist_ok=True)
    offset = COMMANDS.stat().st_size

    def authenticated():
        for session in server.sessions:
            if session.authenticated:
                return session
        return None

    async def handle(line: str) -> bool:
        command, _, rest = line.partition(" ")
        if command == "quit":
            return False
        if command == "pair":
            pairing = server.new_pairing()
            PAIRING.write_text(json.dumps(pairing), encoding="utf-8")
            emit("PAIRING", pairing)
        elif command == "clip":
            emit("OK", {"clipboard_write": write_clipboard_text(rest)})
        elif command == "clipread":
            text = read_clipboard_text()
            emit("CLIPBOARD", {"text": text, "length": len(text or "")})
        elif command == "url":
            await server.broadcast({"type": "url.set", "url": rest})
            emit("OK", {"url_broadcast": rest})
        elif command == "reply":
            key, _, text = rest.partition(" ")
            session = authenticated()
            if session is None:
                emit("ERROR", {"message": "no authenticated session"})
            else:
                ok = await server.request_reply(session, key, text)
                emit("REPLY", {"ok": ok, "key": key})
        elif command == "file":
            session = authenticated()
            if session is None:
                emit("ERROR", {"message": "no authenticated session"})
            else:
                try:
                    transfer_id = await server.send_file(session, Path(rest))
                    emit("FILE_SENT", {"transfer_id": transfer_id, "path": rest})
                except Exception as exc:  # noqa: BLE001 - harness reports failures
                    emit("ERROR", {"message": f"{type(exc).__name__}: {exc}"})
        elif command == "state":
            emit(
                "STATE",
                {
                    "devices": len(server.tokens.devices()),
                    "last_url": server.last_url,
                    "notifications": sorted(server.notifications),
                    "incoming": sorted(p.name for p in server.incoming.iterdir()),
                    "sessions": sum(1 for s in server.sessions if s.authenticated),
                },
            )
        else:
            emit("ERROR", {"message": f"unknown command {command}"})
        return True

    running = True
    while running:
        try:
            size = COMMANDS.stat().st_size
            if size > offset:
                with COMMANDS.open("r", encoding="utf-8") as stream:
                    stream.seek(offset)
                    chunk = stream.read()
                    offset = stream.tell()
                for line in chunk.splitlines():
                    line = line.strip()
                    if line and not await handle(line):
                        running = False
                        break
            elif size < offset:
                offset = size
        except FileNotFoundError:
            COMMANDS.touch()
        await asyncio.sleep(0.25)

    await server.stop()


if __name__ == "__main__":
    asyncio.run(main())
