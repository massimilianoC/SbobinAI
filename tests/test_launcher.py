"""The single cross-platform entry point (sbobinai.py) and --manage-server."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audio_transcript import cli
from audio_transcript.desktop.runtime import port_available

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("sbobinai_launcher", ROOT / "sbobinai.py")
launcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(launcher)


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.config = self.root / "config.local.toml"
        self.calls, self.accepted = [], []
        for name, value in (
            ("ROOT", self.root),
            ("CONFIG", self.config),
            ("ensure_environment", lambda: None),
            ("ensure_ffmpeg", lambda _yes: None),
            ("ensure_license", lambda accept: self.accepted.append(accept)),
            ("cli", self.fake_cli),
        ):
            patcher = patch.object(launcher, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def fake_cli(self, *args):
        self.calls.append([str(item) for item in args])
        if args[0] == "init-config":
            self.config.write_text("")
        return 0

    def test_first_run_creates_folders_config_and_starts_the_wizard(self):
        self.assertEqual(launcher.main([]), 0)
        for name in ("input", "output", "process", "processed"):
            self.assertTrue((self.root / name).is_dir())
        self.assertEqual([call[0] for call in self.calls], ["init-config", "setup", "wizard"])
        self.assertIn(str(self.root / "models"), self.calls[0])
        self.assertNotIn("--yes", self.calls[1])  # downloads are confirmed by the user
        self.assertIn("--manage-server", self.calls[2])
        self.calls.clear()
        launcher.main([])
        self.assertEqual([call[0] for call in self.calls], ["setup", "wizard"])

    def test_the_license_has_its_own_answer(self):
        launcher.main(["install", "--yes"])
        launcher.main(["install", "--accept-license"])
        self.assertEqual(self.accepted, [False, True])  # consent to downloads is not enough

    def test_commands_get_the_config_and_the_server_only_when_needed(self):
        self.config.write_text("")
        added = ["--config", str(self.config)]
        for argv, expected in (
            (["run", "--limit", "1"], ["run", "--limit", "1", *added, "--manage-server"]),
            (["run", "--config=x.toml"], ["run", "--config=x.toml", "--manage-server"]),
            (["setup", "--dry-run"], ["setup", "--dry-run", *added]),
            (["run", "--help"], ["run", "--help"]),
            (["man"], ["man"]),
        ):
            self.calls.clear()
            launcher.main(argv)
            self.assertEqual(self.calls, [expected])


class ManageServerTests(unittest.TestCase):
    def run_doctor(self, *extra, start_error=None):
        order = []

        @contextlib.contextmanager
        def runtime(config, warn=None):
            if start_error:
                raise RuntimeError(start_error)
            order.append("start")
            yield {}
            order.append("stop")

        def doctor(config, as_json):
            order.append("doctor")
            return 0

        with (
            patch("audio_transcript.desktop.runtime.managed_runtime", runtime),
            patch.object(cli, "_doctor", doctor),
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            status = cli.main(["doctor", "--backend", "mock", *extra])
        return status, order, err.getvalue()

    def test_server_wraps_the_command_only_on_request(self):
        self.assertEqual(self.run_doctor()[:2], (0, ["doctor"]))
        self.assertEqual(self.run_doctor("--manage-server")[:2], (0, ["start", "doctor", "stop"]))

    def test_start_failure_is_reported_and_the_command_does_not_run(self):
        status, order, err = self.run_doctor("--manage-server", start_error="port is occupied")
        self.assertEqual((status, order), (1, []))
        self.assertIn("port is occupied", err)


class PortTests(unittest.TestCase):
    def test_listening_port_is_busy_and_a_just_closed_one_is_free(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen()
            port = server.getsockname()[1]
            server.settimeout(5)
            self.assertFalse(port_available(port))
            server.accept()[0].close()  # the connection made by the check itself
            with socket.create_connection(("127.0.0.1", port), timeout=5) as client:
                accepted, _ = server.accept()
                accepted.close()  # the server side closes first: TIME_WAIT on its port
                client.recv(1)
        self.assertTrue(port_available(port))


if __name__ == "__main__":
    unittest.main()
