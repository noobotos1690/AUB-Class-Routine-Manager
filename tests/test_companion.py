"""Protocol and transport tests for the desktop companion agent."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import ssl
import sys
import tempfile
import unittest
from pathlib import Path

from aub_routine.companion import protocol as p
from aub_routine.companion.security import TokenStore
from aub_routine.companion.server import CompanionServer


class FramingTests(unittest.TestCase):
    def test_json_frame_roundtrip(self) -> None:
        frame = p.encode_json({"type": "clip.set", "text": "héllo\nworld"})

        async def read() -> dict:
            reader = asyncio.StreamReader()
            reader.feed_data(frame)
            reader.feed_eof()
            kind, body = await p.read_frame(reader)
            self.assertEqual(kind, p.FRAME_JSON)
            return p.decode_json(body)

        message = asyncio.run(read())
        self.assertEqual(message["text"], "héllo\nworld")

    def test_oversized_json_frame_is_rejected(self) -> None:
        with self.assertRaises(p.ProtocolError):
            p.encode_json({"type": "clip.set", "text": "x" * (p.MAX_FRAME + 10)})

    def test_binary_chunk_roundtrip(self) -> None:
        transfer_id = p.new_transfer_id()
        frame = p.encode_binary(transfer_id, 7, b"payload")
        body = frame[5:]
        parsed_id, seq, data = p.parse_binary(body)
        self.assertEqual(parsed_id, transfer_id)
        self.assertEqual(seq, 7)
        self.assertEqual(data, b"payload")

    def test_binary_chunk_requires_16_byte_id(self) -> None:
        with self.assertRaises(p.ProtocolError):
            p.encode_binary(b"short", 0, b"x")

    def test_short_binary_body_is_rejected(self) -> None:
        with self.assertRaises(p.ProtocolError):
            p.parse_binary(b"only-16-bytes-xx")

    def test_hash_limit_is_enforced(self) -> None:
        oversized = "a" * (p.MAX_CLIPBOARD_CHARS + 1)
        with self.assertRaises(p.ProtocolError):
            p.validate_clipboard(oversized)


class UrlValidationTests(unittest.TestCase):
    def test_http_and_https_pass(self) -> None:
        self.assertEqual(p.validate_url("https://example.com/a?b=1"), "https://example.com/a?b=1")
        self.assertEqual(p.validate_url("http://192.168.0.4/"), "http://192.168.0.4/")

    def test_dangerous_schemes_are_rejected(self) -> None:
        for candidate in (
            "javascript:alert(1)",
            "file:///C:/Windows/System32",
            "intent://scan/#Intent;scheme=zxing;end",
            "data:text/html,<script>alert(1)</script>",
            "https://",
            "/relative/path",
        ):
            with self.assertRaises(p.ProtocolError, msg=candidate):
                p.validate_url(candidate)


class TokenStoreTests(unittest.TestCase):
    def test_issue_verify_revoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = TokenStore(Path(tmp) / "devices.json")
            client_id, token = store.issue("Pixel", "android")

            self.assertEqual(store.verify(token)["client_id"], client_id)
            self.assertIsNone(store.verify("not-a-token"))
            self.assertTrue(store.revoke(client_id))
            self.assertIsNone(store.verify(token))

    def test_tokens_are_stored_hashed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "devices.json"
            store = TokenStore(path)
            _, token = store.issue("Pixel", "android")
            self.assertNotIn(token, path.read_text(encoding="utf-8"))
            self.assertIn(hashlib.sha256(token.encode()).hexdigest(),
                          path.read_text(encoding="utf-8"))


class ClipboardLoopTests(unittest.TestCase):
    def test_recent_digest_is_not_echoed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            server = CompanionServer(Path(tmp), port=0, watch_clipboard=False)
            digest = p.text_digest("copied on the phone")
            self.assertTrue(server.should_broadcast(digest))
            server.note_clipboard(digest)
            self.assertFalse(server.should_broadcast(digest))


class CompanionSessionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.server = CompanionServer(
            Path(self.tmp.name), host="127.0.0.1", port=0, watch_clipboard=False
        )
        await self.server.start()
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.context.check_hostname = False
        self.context.verify_mode = ssl.CERT_NONE
        self.reader: asyncio.StreamReader | None = None
        self.writer: asyncio.StreamWriter | None = None

    async def asyncTearDown(self) -> None:
        if self.writer is not None:
            self.writer.close()
            with contextlib.suppress(Exception):
                await self.writer.wait_closed()
        await self.server.stop()
        self.tmp.cleanup()

    async def connect(self) -> None:
        self.reader, self.writer = await asyncio.open_connection(
            "127.0.0.1", self.server.port, ssl=self.context
        )

    async def send(self, message: dict) -> None:
        assert self.writer is not None
        self.writer.write(p.encode_json(message))
        await self.writer.drain()

    async def receive(self) -> dict:
        assert self.reader is not None
        kind, body = await asyncio.wait_for(p.read_frame(self.reader), timeout=5)
        self.assertEqual(kind, p.FRAME_JSON)
        return p.decode_json(body)

    async def pair(self) -> dict:
        pairing = self.server.new_pairing()
        await self.send({
            "type": "pair.request", "code": pairing["code"],
            "device_name": "Test Phone", "platform": "android",
        })
        reply = await self.receive()
        self.assertEqual(reply["type"], "pair.ok")
        return reply

    async def test_pair_then_hello(self) -> None:
        await self.connect()
        reply = await self.pair()
        self.assertEqual(reply["desktop"]["platform"], "windows")
        self.assertEqual(len(reply["token"]), 43)

        await self.send({"type": "hello", "token": reply["token"], "protocol": 1})
        hello = await self.receive()
        self.assertEqual(hello["type"], "hello.ok")
        self.assertIn("clipboard", hello["capabilities"])

    async def test_messages_before_hello_are_refused(self) -> None:
        await self.connect()
        await self.send({"type": "clip.set", "text": "hi", "hash": p.text_digest("hi")})
        reply = await self.receive()
        self.assertEqual(reply["type"], "error")
        self.assertEqual(reply["code"], "unauthenticated")

    async def test_wrong_code_keeps_pairing_open(self) -> None:
        pair = self.server.new_pairing()
        await self.connect()
        await self.send({"type": "pair.request", "code": "000000" if pair["code"] != "000000"
                         else "111111", "device_name": "Test"})
        rejected = await self.receive()
        self.assertEqual(rejected["type"], "pair.rejected")
        self.assertIn("wrong code", rejected["reason"])

        await self.send({"type": "pair.request", "code": pair["code"], "device_name": "Test"})
        self.assertEqual((await self.receive())["type"], "pair.ok")

    async def test_pairing_is_attempt_limited(self) -> None:
        pair = self.server.new_pairing()
        wrong = "111111" if pair["code"] != "111111" else "222222"
        await self.connect()
        for _ in range(p.PAIRING_MAX_ATTEMPTS):
            await self.send({"type": "pair.request", "code": wrong, "device_name": "Test"})
            await self.receive()

        await self.send({"type": "pair.request", "code": pair["code"], "device_name": "Test"})
        rejected = await self.receive()
        self.assertEqual(rejected["type"], "pair.rejected")
        self.assertIn("too many attempts", rejected["reason"])

    async def test_revoked_token_is_fatal(self) -> None:
        await self.connect()
        paired = await self.pair()
        token = paired["token"]
        self.server.tokens.revoke(paired["client_id"])

        await self.send({"type": "hello", "token": token, "protocol": 1})
        error = await self.receive()
        self.assertEqual(error["code"], "bad_token")
        self.assertTrue(error["fatal"])

    async def test_clipboard_message_is_acknowledged(self) -> None:
        await self.connect()
        await self.pair()
        text = "multiline\nunicode ✓"
        await self.send({"type": "clip.set", "text": text, "hash": p.text_digest(text), "id": "1"})
        reply = await self.receive()
        self.assertEqual(reply["type"], "ack")
        self.assertEqual(reply["id"], "1")

    async def test_invalid_url_keeps_session_alive(self) -> None:
        await self.connect()
        await self.pair()
        await self.send({"type": "url.set", "url": "javascript:alert(1)"})
        error = await self.receive()
        self.assertEqual(error["code"], "invalid_url")
        self.assertFalse(error["fatal"])

        await self.send({"type": "ping", "id": "9"})
        self.assertEqual((await self.receive())["type"], "pong")

    async def test_file_transfer_is_verified_and_saved(self) -> None:
        await self.connect()
        await self.pair()
        payload = b"AUB companion test payload\n" * 5000

        offered = p.new_transfer_id().hex()
        await self.send({
            "type": "file.offer", "transfer_id": offered, "name": "notes.txt",
            "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
        })
        accept = await self.receive()
        self.assertEqual(accept["type"], "file.accept")
        self.assertEqual(accept["transfer_id"], offered, "the receiver must echo the sender's id")
        transfer_id = bytes.fromhex(accept["transfer_id"])

        for seq, offset in enumerate(range(0, len(payload), p.CHUNK_BYTES)):
            self.writer.write(
                p.encode_binary(transfer_id, seq, payload[offset:offset + p.CHUNK_BYTES])
            )
        await self.writer.drain()

        await self.send({"type": "file.done", "transfer_id": accept["transfer_id"]})
        saved = await self.receive()
        self.assertEqual(saved["type"], "file.saved")
        stored = self.server.incoming / saved["name"]
        self.assertTrue(stored.exists())
        self.assertEqual(stored.read_bytes(), payload)
        self.assertEqual(list(self.server.incoming.glob("*.part")), [])

    async def test_checksum_mismatch_is_reported(self) -> None:
        await self.connect()
        await self.pair()
        payload = b"tampered"

        await self.send({
            "type": "file.offer", "transfer_id": p.new_transfer_id().hex(),
            "name": "bad.bin", "size": len(payload), "sha256": "0" * 64,
        })
        accept = await self.receive()
        self.writer.write(p.encode_binary(bytes.fromhex(accept["transfer_id"]), 0, payload))
        await self.writer.drain()
        await self.send({"type": "file.done", "transfer_id": accept["transfer_id"]})

        failed = await self.receive()
        self.assertEqual(failed["type"], "file.failed")
        self.assertEqual(list(self.server.incoming.iterdir()), [])

    async def test_abort_removes_partial_file(self) -> None:
        await self.connect()
        await self.pair()

        await self.send({
            "type": "file.offer", "transfer_id": p.new_transfer_id().hex(),
            "name": "partial.bin", "size": 10, "sha256": "0" * 64,
        })
        accept = await self.receive()
        self.writer.write(p.encode_binary(bytes.fromhex(accept["transfer_id"]), 0, b"12345"))
        await self.writer.drain()
        await self.send({"type": "file.abort", "transfer_id": accept["transfer_id"]})
        await self.send({"type": "ping", "id": "2"})
        await self.receive()
        self.assertEqual(list(self.server.incoming.glob("*.part")), [])

    async def test_file_name_cannot_escape_the_incoming_directory(self) -> None:
        await self.connect()
        await self.pair()
        payload = b"x"

        await self.send({
            "type": "file.offer", "transfer_id": p.new_transfer_id().hex(),
            "name": "../../evil.txt", "size": 1,
            "sha256": hashlib.sha256(payload).hexdigest(),
        })
        accept = await self.receive()
        self.writer.write(p.encode_binary(bytes.fromhex(accept["transfer_id"]), 0, payload))
        await self.writer.drain()
        await self.send({"type": "file.done", "transfer_id": accept["transfer_id"]})
        saved = await self.receive()

        self.assertEqual(saved["name"], "evil.txt")
        self.assertTrue((self.server.incoming / "evil.txt").exists())
        self.assertFalse((Path(self.tmp.name).parent / "evil.txt").exists())

    async def test_duplicate_file_names_get_a_suffix(self) -> None:
        first = self.server.unique_path("report.pdf")
        first.write_bytes(b"one")
        second = self.server.unique_path("report.pdf")
        self.assertEqual(second.name, "report (2).pdf")

    async def test_unknown_message_type_is_reported(self) -> None:
        await self.connect()
        await self.pair()
        await self.send({"type": "nope"})
        error = await self.receive()
        self.assertEqual(error["code"], "unknown_type")
        self.assertFalse(error["fatal"])

    async def test_notification_state_is_tracked(self) -> None:
        await self.connect()
        await self.pair()
        await self.send({
            "type": "notif.post", "key": "0|com.app|1", "app": "Messages",
            "package": "com.app", "title": "Ada", "text": "See you at 5", "has_reply": True,
        })
        self.assertEqual((await self.receive())["type"], "ack")
        self.assertIn("0|com.app|1", self.server.notifications)

        await self.send({"type": "notif.remove", "key": "0|com.app|1"})
        self.assertEqual((await self.receive())["type"], "ack")
        self.assertNotIn("0|com.app|1", self.server.notifications)


@unittest.skipUnless(sys.platform == "win32", "Windows clipboard only")
class WindowsClipboardTests(unittest.TestCase):
    def test_roundtrip_preserves_unicode_and_newlines(self) -> None:
        from aub_routine.companion import bridge

        original = bridge.read_clipboard_text()
        try:
            text = "AUB ✓\nSecond line\tTabbed"
            self.assertTrue(bridge.write_clipboard_text(text))
            self.assertEqual(bridge.read_clipboard_text(), text)
        finally:
            if original is not None:
                bridge.write_clipboard_text(original)


if __name__ == "__main__":
    unittest.main()
