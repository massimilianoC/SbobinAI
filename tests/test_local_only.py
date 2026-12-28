"""Recordings stay on this computer: model server requests, media opening and downloads."""

import http.server
import os
import re
import shutil
import subprocess
import tempfile
import threading
import types
import unittest
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from audio_transcript.adapters import loopback
from audio_transcript.adapters.download import DownloadError, download_verified
from audio_transcript.adapters.ffmpeg import FFmpegProcessor, media_input
from audio_transcript.adapters.llamacpp import LlamaCppBackend
from audio_transcript.application.pipeline import MEDIA_SUFFIXES
from audio_transcript.desktop import runtime
from audio_transcript.domain.models import TranscriptionError

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def site(status=200, body=b'{"status": "ok"}', headers=()):
    """A local HTTP server; yields its address and the requests that reached it."""
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            seen.append((self.path, self.headers.get("Authorization")))
            self.send_response(status)
            for name, value in headers:
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_POST = do_GET

        def log_message(self, *_args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.handle_error = lambda *_args: None  # a client that stops early is expected
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", seen
    finally:
        server.shutdown()
        server.server_close()


class ModelServerTests(unittest.TestCase):
    def test_requests_go_straight_to_this_computer(self):
        with site() as (address, reached), site() as (other, elsewhere):
            settings = {"http_proxy": other, "HTTP_PROXY": other, "no_proxy": "", "NO_PROXY": ""}
            with (
                patch.dict(os.environ, settings),
                patch.object(urllib.request, "getproxies", return_value={"http": other}),
            ):
                backend = LlamaCppBackend(base_url=address)
                backend._get_json("/health", purpose="check")
                backend._post_json("/v1/chat/completions", {"audio": "x"}, purpose="send")
        self.assertEqual([path for path, _ in reached], ["/health", "/v1/chat/completions"])
        self.assertEqual(elsewhere, [])

    def test_an_answer_cannot_send_the_request_somewhere_else(self):
        with site() as (other, elsewhere):
            with site(302, b"", [("Location", other)]) as (address, _):
                with self.assertRaises(urllib.error.HTTPError) as raised:
                    loopback.open_local(address, timeout=5)
                raised.exception.close()
        self.assertEqual(elsewhere, [])

    def test_the_session_key_is_sent_only_while_our_server_runs(self):
        with site() as (address, reached):
            with loopback.session_key("k1"):
                loopback.open_local(address, timeout=5).close()
            loopback.open_local(address, timeout=5).close()
        self.assertEqual([key for _, key in reached], ["Bearer k1", None])

    def test_every_start_has_a_new_key_that_is_not_an_option(self):
        started = []

        class Process:
            def __init__(self, args, **options):
                started.append((args, options["env"]))

            def poll(self):
                return 1

        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder) / "m.gguf"
            model.write_bytes(b"")
            server = types.SimpleNamespace(
                port=18288, model_path=model, projector_path=model, gpu_layers=None,
                context_size=4096, parallel=1, alias="m", state_dir=Path(folder),
            )  # fmt: skip
            config = types.SimpleNamespace(
                backend="llamacpp", server=server, prepare_only=False,
                base_url="http://127.0.0.1:18288", process_dir=Path(folder),
            )  # fmt: skip
            selection = types.SimpleNamespace(
                warning=None, runtime_dir=Path(folder), backend="metal", device="MTL0", threads=None
            )
            with (
                patch.object(runtime.cli, "_select_backend", return_value=selection),
                patch.object(runtime, "find_executable", return_value=Path("llama-server")),
                patch.object(runtime, "port_available", return_value=True),
                patch.object(runtime.subprocess, "Popen", Process),
                patch.object(runtime, "os", types.SimpleNamespace(name="posix", environ={})),
            ):
                for _ in range(2):
                    with self.assertRaises(RuntimeError), runtime.managed_runtime(config):
                        pass
        keys = [env["LLAMA_API_KEY"] for _, env in started]
        self.assertEqual(len(set(keys)), 2)
        for (args, env), key in zip(started, keys, strict=True):
            self.assertGreaterEqual(len(key), 40)
            self.assertNotIn(key, " ".join(args))
            self.assertEqual(args[args.index("--host") + 1], "127.0.0.1")
            self.assertEqual(env["LLAMA_ARG_CORS_ORIGINS"], "localhost")
            self.assertEqual(env["LLAMA_ARG_ENDPOINT_SLOTS"], "0")
        self.assertIsNone(loopback._key)

    def test_the_windows_launcher_uses_the_same_limits(self):
        text = (ROOT / "scripts" / "start-llamacpp.ps1").read_text(encoding="utf-8")
        start = text.index("Start-Process -FilePath $executablePath")
        for name, value in runtime.server_environment("k").items():
            if name.startswith("LLAMA_ARG_") and name != "LLAMA_ARG_OFFLINE":
                self.assertIn(f"$env:{name} = '{value}'", text[:start])


class DownloadLimitTests(unittest.TestCase):
    def test_a_publisher_cannot_fill_the_disk(self):
        with tempfile.TemporaryDirectory() as folder, site(body=b"x" * 5_000_000) as (address, _):
            target = Path(folder) / "model"
            with self.assertRaises(DownloadError) as raised:
                download_verified(address, target, sha256="0" * 64, size_bytes=1000)
            self.assertTrue(raised.exception.permanent)
            self.assertFalse(target.exists())
            self.assertLessEqual(sum(p.stat().st_size for p in Path(folder).iterdir()), 1000)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
class MediaInputTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.processor = FFmpegProcessor()

    def tone(self, name: str, *options: str) -> Path:
        path = self.root / name
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=1", *options, str(path)],
            check=True,
        )
        return path

    def test_a_recording_cannot_name_other_files(self):
        self.tone("other.wav")
        for name in ("list.mp3", "list.wav", "list.m4a"):
            path = self.root / name
            path.write_text("ffconcat version 1.0\nfile other.wav\n", encoding="utf-8")
            with self.assertRaises(TranscriptionError):
                self.processor.probe(path)
            with self.assertRaises(TranscriptionError):
                self.processor.export_audio(path, self.root / "out.flac", sample_rate=16000)

    def test_the_supported_recordings_still_open(self):
        special = {".alac": ("-c:a", "alac", "-f", "ipod"), ".opus": ("-ar", "48000")}
        opened = set()
        for suffix in sorted(MEDIA_SUFFIXES):
            try:
                path = self.tone(f"a{suffix}", *special.get(suffix, ()))
            except subprocess.CalledProcessError:
                continue  # this FFmpeg has no encoder for it
            self.assertGreater(self.processor.probe(path).duration, 0.5, suffix)
            opened.add(suffix)
        self.assertGreaterEqual(opened, {".wav", ".flac", ".m4a", ".mp4", ".mkv", ".mov"})

    def test_every_command_on_a_recording_uses_the_limited_input(self):
        self.assertEqual(media_input(Path("x"))[:2], ["-protocol_whitelist", "file"])
        source = ROOT / "src" / "audio_transcript"
        for name in ("adapters/ffmpeg.py", "adapters/desktop_media.py", "desktop/results.py"):
            text = (source / name).read_text(encoding="utf-8")
            direct = re.findall(r'"-i",\s*str\((?:source|path)\)', text)
            self.assertEqual(len(direct), int(name.endswith("ffmpeg.py")), name)  # media_input
            self.assertIn("media_input(", text)


if __name__ == "__main__":
    unittest.main()
