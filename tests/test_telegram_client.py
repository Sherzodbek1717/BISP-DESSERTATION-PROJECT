"""Tests of the real Telegram client and the bot's main loop, against a small local web server."""

import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import TestCase, mock

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, override_settings

from telegram_bot import client as client_module
from telegram_bot.client import TelegramClient, TelegramError


class FakeTelegram(BaseHTTPRequestHandler):
    """Answers with whatever the test put in `replies`: (HTTP status, body bytes)."""

    replies, requests = {}, []

    def _answer(self):
        length = int(self.headers.get("Content-Length") or 0)
        method = self.path.rsplit("/", 1)[-1]
        self.requests.append((method, json.loads(self.rfile.read(length) or b"{}")))
        status, body = self.replies[method]
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = _answer

    def log_message(self, *args):
        pass


def ok(result):
    return 200, json.dumps({"ok": True, "result": result}).encode()


class ClientTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.server = HTTPServer(("127.0.0.1", 0), FakeTelegram)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.patches = [
            mock.patch.object(client_module, "API_URL", base + "/bot{token}/{method}"),
            mock.patch.object(client_module, "FILE_URL", base + "/file/bot{token}/{path}"),
        ]
        for patch in cls.patches:
            patch.start()

    @classmethod
    def tearDownClass(cls):
        for patch in cls.patches:
            patch.stop()
        cls.server.shutdown()
        cls.server.server_close()
        super().tearDownClass()

    def setUp(self):
        FakeTelegram.replies, FakeTelegram.requests = {}, []
        self.client = TelegramClient("TEST", timeout=5)

    def test_token_is_required(self):
        with self.assertRaisesMessage("TELEGRAM_BOT_TOKEN"):
            TelegramClient("")

    def assertRaisesMessage(self, text):
        return self.assertRaisesRegex(TelegramError, text)

    def test_message_with_buttons(self):
        FakeTelegram.replies["sendMessage"] = ok({"message_id": 7})
        self.assertEqual(self.client.send_message(5, "Hi", [("Loaded", "status:1:loaded")]), {"message_id": 7})
        method, sent = FakeTelegram.requests[0]
        self.assertEqual((method, sent["chat_id"], sent["text"]), ("sendMessage", 5, "Hi"))
        self.assertEqual(sent["reply_markup"]["inline_keyboard"][0][0]["callback_data"], "status:1:loaded")

    def test_empty_values_are_left_out(self):
        FakeTelegram.replies["getUpdates"] = ok([])
        self.assertEqual(self.client.get_updates(), [])
        self.assertNotIn("offset", FakeTelegram.requests[0][1])

    def test_file_download(self):
        FakeTelegram.replies.update({"getFile": ok({"file_path": "photos/pod.jpg"}), "pod.jpg": (200, b"image-bytes")})
        self.assertEqual(self.client.download_file("abc"), b"image-bytes")

    def test_telegram_error_text_is_kept(self):
        body = json.dumps({"ok": False, "description": "Forbidden: bot was blocked by the user"}).encode()
        FakeTelegram.replies["sendMessage"] = (403, body)
        with self.assertRaisesMessage("blocked by the user"):
            self.client.send_message(5, "Hi")

    def test_html_error_page_does_not_crash_the_client(self):
        FakeTelegram.replies["getUpdates"] = (502, b"<html>502 Bad Gateway</html>")
        with self.assertRaisesMessage("HTTP 502"):
            self.client.get_updates()

    def test_reply_that_is_not_json(self):
        FakeTelegram.replies["getMe"] = (200, b"<html>login page</html>")
        with self.assertRaisesMessage("Network error calling getMe"):
            self.client.call("getMe")

    def test_missing_file(self):
        FakeTelegram.replies.update({"getFile": ok({"file_path": "photos/gone.jpg"}), "gone.jpg": (404, b"")})
        with self.assertRaisesMessage("Could not download file"):
            self.client.download_file("abc")

    def test_no_connection(self):
        with mock.patch.object(client_module, "API_URL", "http://127.0.0.1:9/bot{token}/{method}"):
            with self.assertRaisesMessage("Network error"):
                self.client.call("getMe")


@override_settings(TELEGRAM_BOT_TOKEN="TEST")
class RunBotTests(SimpleTestCase):
    """The main loop: it must keep running after an outage or a bad update."""

    def run_bot(self, updates):
        module = "telegram_bot.management.commands.run_telegram_bot"
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch(f"{module}.TelegramClient") as client,
            mock.patch(f"{module}.handle_update") as handle,
            mock.patch(f"{module}.time.sleep") as sleep,
            mock.patch(f"{module}.close_old_connections"),
        ):
            client.return_value.call.return_value = {"username": "test_bot"}
            client.return_value.get_updates.side_effect = updates
            handle.side_effect = lambda update, _: 1 / 0 if update.get("bad") else None
            call_command("run_telegram_bot", stdout=out, stderr=err)
        return client.return_value, handle, sleep, out.getvalue(), err.getvalue()

    def test_continues_after_an_outage(self):
        client, handle, sleep, out, err = self.run_bot(
            [TelegramError("getUpdates failed: HTTP 502"), [{"update_id": 10}], KeyboardInterrupt]
        )
        self.assertIn("retrying in 5 s", err)
        sleep.assert_called_once_with(5)
        self.assertEqual(handle.call_count, 1)
        self.assertIn("Bot stopped", out)
        # The next request asks for updates after the one already handled.
        self.assertEqual(client.get_updates.call_args.kwargs["offset"], 11)

    def test_one_bad_update_does_not_stop_the_others(self):
        with self.assertLogs("telegram_bot", level="ERROR"):
            _, handle, *_ = self.run_bot([[{"update_id": 1, "bad": True}, {"update_id": 2}], KeyboardInterrupt])
        self.assertEqual(handle.call_count, 2)

    @override_settings(TELEGRAM_BOT_TOKEN="")
    def test_explains_a_missing_token(self):
        with self.assertRaisesRegex(CommandError, "TELEGRAM_BOT_TOKEN"):
            call_command("run_telegram_bot")
