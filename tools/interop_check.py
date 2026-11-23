"""End-to-end check: the Dart client against the Python agent over real TLS.

Runs the pairing handshake, clipboard text, a URL and a file transfer, then verifies the
desktop side actually received each artifact. This is the closest thing to testing the
phone app without a phone.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aub_routine.companion.bridge import read_clipboard_text, write_clipboard_text
from aub_routine.companion.server import CompanionServer

APP_DIR = Path(__file__).resolve().parents[1] / "companion_app"


def dart_command() -> list[str] | None:
    """Flutter ships a `dart.bat` shim; Windows needs the real executable."""
    found = shutil.which("dart")
    if not found:
        return None
    path = Path(found)
    if path.suffix.lower() in {".bat", ".cmd", ".ps1"}:
        executable = path.parent / "cache" / "dart-sdk" / "bin" / "dart.exe"
        if executable.exists():
            return [str(executable)]
        return ["cmd", "/c", "dart"]
    return [str(path)]


async def run() -> int:
    command = dart_command()
    if command is None:
        print("SKIP: dart is not on PATH")
        return 0

    root = Path(tempfile.mkdtemp(prefix="aub-interop-"))
    payload = root / "probe-payload.txt"
    content = "interop payload ✓\nsecond line\n"
    payload.write_text(content, encoding="utf-8")
    original_clipboard = read_clipboard_text()

    server = CompanionServer(root / "data", host="127.0.0.1", port=0, watch_clipboard=False)
    await server.start()
    pairing = server.new_pairing()

    process = await asyncio.create_subprocess_exec(
        *command, "run", "tool/probe.dart",
        "127.0.0.1", str(server.port), pairing["code"], str(payload),
        cwd=str(APP_DIR),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=240)
    finally:
        await server.stop()
        if original_clipboard is not None:
            write_clipboard_text(original_clipboard)

    text = stdout.decode("utf-8", "replace").strip().splitlines()
    report: dict = {}
    for line in text:
        if line.startswith("{"):
            report = json.loads(line)

    failures: list[str] = []
    if process.returncode != 0:
        failures.append(f"probe exited {process.returncode}: {stderr.decode('utf-8', 'replace')[-600:]}")
    if not report.get("paired"):
        failures.append("pairing did not complete")
    if report.get("clipboard") is not True:
        failures.append("clipboard message was not acknowledged")
    if report.get("url") is not True:
        failures.append("url message was not acknowledged")
    if report.get("file") is not True:
        failures.append("file offer was not accepted")
    if server.last_url != "https://aub.edu.bd/notice":
        failures.append(f"desktop did not record the url: {server.last_url!r}")

    received = server.incoming / "probe-payload.txt"
    if not received.exists():
        failures.append("desktop did not save the file")
    elif received.read_text(encoding="utf-8") != content:
        failures.append("saved file content differs")
    if list(server.incoming.glob("*.part")):
        failures.append("a partial file was left behind")
    if len(server.tokens.devices()) != 1:
        failures.append("pairing token was not stored")

    print(json.dumps({
        "paired": report.get("paired"),
        "clipboard": report.get("clipboard"),
        "url": report.get("url"),
        "file": report.get("file"),
        "desktop_saved": str(received),
        "url_recorded": server.last_url,
        "devices": len(server.tokens.devices()),
        "phases": report.get("phases"),
        "events": report.get("events"),
        "probe_stderr": stderr.decode("utf-8", "replace").strip().splitlines()[-5:],
    }, indent=2))

    for failure in failures:
        print(f"FAIL: {failure}")
    shutil.rmtree(root, ignore_errors=True)
    if failures:
        return 1
    print("PASS: Dart client and Python agent interoperate")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run()))
