"""One-folder installation: advice, downloads, configuration and a careful uninstall."""

from __future__ import annotations

import contextlib
import hashlib
import http.server
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
import zipfile
from importlib.metadata import Distribution
from pathlib import Path
from unittest.mock import Mock, patch

from audio_transcript.adapters import machine, shortcuts, vad
from audio_transcript.adapters.download import DownloadError, download_verified, sha256_file
from audio_transcript.application import installation as ins
from audio_transcript.application import installer, locations
from audio_transcript.application import resources as res
from audio_transcript.desktop import about, packaged, services
from audio_transcript.desktop import setup_bridge as setup

ROOT = Path(__file__).resolve().parents[1]
GIB = installer.GIB


class Folder(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.top = Path(temporary.name).resolve()
        real = patch.object(shortcuts, "create_shortcuts", side_effect=AssertionError("Desktop"))
        real.start()  # a test never writes to the real Desktop
        self.addCleanup(real.stop)
        self.root = self.top / "SbobinAI"

    def installation(self) -> ins.Layout:
        """A small but complete installation with a recording, a transcript and settings."""
        self.root.mkdir()
        ins.create_record(self.root, "1", "macos-arm64")
        layout = ins.Layout(self.root)
        layout.create_folders()
        files = {
            "program/python/python": b"python",
            "program/app.py": b"app",
            "engine/model/model.gguf": b"model" * 100,
            "README.txt": b"read me",
        }
        for name, content in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        ins.add_to_record(self.root, [self.root / name for name in files])
        (layout.data / "input" / "talk.wav").write_bytes(b"recording")
        (layout.data / "output" / "talk.txt").write_bytes(b"transcript")
        (layout.logs / "app.log").write_bytes(b"log")
        layout.settings_file.write_text("{}")
        return layout

    def change_record(self, **values):
        record = json.loads((self.root / ins.MARKER).read_text())
        record.update(values)
        (self.root / ins.MARKER).write_text(json.dumps(record))


class UninstallTests(Folder):
    def test_the_default_removes_the_program_and_keeps_recordings_and_transcripts(self):
        layout = self.installation()
        plan = ins.plan_uninstall(self.root)
        self.assertEqual([group.files for group in plan.groups], [3, 1, 2])
        self.assertEqual((plan.data.files, plan.data.bytes), (2, 19))
        result = ins.uninstall(self.root)
        self.assertEqual((result.failed, result.kept, result.data_kept), ([], [], True))
        self.assertEqual([path.name for path in self.root.iterdir()], [ins.DATA])
        self.assertEqual((layout.data / "input" / "talk.wav").read_bytes(), b"recording")
        self.assertEqual((layout.data / "output" / "talk.txt").read_bytes(), b"transcript")
        # The kept data can be adopted by a new installation.
        self.assertEqual(ins.check_target(self.root), "data")

    def test_everything_goes_only_with_the_explicit_choice(self):
        self.installation()
        self.assertEqual(ins.uninstall(self.root, delete_data=True).failed, [])
        self.assertFalse(self.root.exists())

    def test_a_folder_without_our_record_is_refused(self):
        self.root.mkdir()
        (self.root / "letter.txt").write_text("mine")
        for content in (None, "{}", "not json", json.dumps({"product": "Other", "schema": 1})):
            if content is not None:
                (self.root / ins.MARKER).write_text(content)
            with self.assertRaises(ins.InstallationError):
                ins.uninstall(self.root, delete_data=True)
        self.assertEqual((self.root / "letter.txt").read_text(), "mine")

    def test_files_the_installer_did_not_record_stay_and_are_named(self):
        self.installation()
        (self.root / "program" / "notes.txt").write_text("mine")
        (self.root / "engine" / "model" / "own.gguf").write_text("mine")
        result = ins.uninstall(self.root)
        self.assertEqual(sorted(result.kept), ["engine/model/own.gguf", "program/notes.txt"])
        self.assertEqual((self.root / "program" / "notes.txt").read_text(), "mine")

    def test_a_hostile_record_cannot_reach_outside_or_into_the_recordings(self):
        layout = self.installation()
        victim = self.top / "victim.txt"
        victim.write_text("mine")
        hostile = [
            "../victim.txt",
            str(victim),
            "program/../../victim.txt",
            "C:/Windows/system.ini",
            "..\\victim.txt",
            "data/input/talk.wav",
            "DATA/input/talk.wav",
            "",
            7,
            None,
        ]
        self.change_record(files=hostile, trees=["..", "data"])
        self.assertEqual(len(ins.plan_uninstall(self.root).refused), len(hostile))
        result = ins.uninstall(self.root)
        self.assertEqual(victim.read_text(), "mine")
        self.assertTrue((layout.data / "input" / "talk.wav").is_file())
        self.assertIn("../victim.txt", result.kept)

    @unittest.skipIf(os.name == "nt", "symbolic links need a privilege on Windows")
    def test_links_are_removed_or_left_but_never_followed(self):
        layout = self.installation()
        outside = self.top / "outside"
        (outside / "sub").mkdir(parents=True)
        (outside / "photo.jpg").write_text("mine")
        (outside / "sub" / "model.gguf").write_text("mine")
        (layout.cache / "link").symlink_to(outside)  # inside a folder the app owns
        (layout.data / "input" / "link").symlink_to(outside)
        (self.root / "engine" / "swap").symlink_to(outside / "sub")  # a recorded parent
        ins.add_to_record(self.root, [self.root / "engine" / "swap" / "model.gguf"])
        result = ins.uninstall(self.root, delete_data=True)
        self.assertEqual((outside / "photo.jpg").read_text(), "mine")
        self.assertEqual((outside / "sub" / "model.gguf").read_text(), "mine")
        self.assertIn("engine/swap/model.gguf", result.kept)
        self.assertFalse(layout.cache.exists())
        self.assertFalse(layout.data.exists())

    @unittest.skipIf(os.name == "nt", "symbolic links need a privilege on Windows")
    def test_linked_folders_and_records_are_refused(self):
        self.installation()
        alias = self.top / "alias"
        alias.symlink_to(self.root)
        with self.assertRaises(ins.InstallationError):
            ins.uninstall(alias)
        other = self.top / "other"
        other.mkdir()
        (other / ins.MARKER).symlink_to(self.root / ins.MARKER)
        with self.assertRaises(ins.InstallationError):
            ins.uninstall(other)
        # A data folder replaced by a link: the link goes, what it points to stays.
        data = self.root / ins.DATA
        data.rename(self.top / "moved")
        data.symlink_to(self.top / "moved")
        ins.uninstall(self.root, delete_data=True)
        self.assertTrue((self.top / "moved" / "input" / "talk.wav").is_file())

    def test_a_failure_keeps_the_record_so_the_uninstall_can_be_repeated(self):
        self.installation()
        with patch.object(ins, "_remove_file", side_effect=lambda p, r: r.failed.append(str(p))):
            self.assertTrue(ins.uninstall(self.root).failed)
        self.assertTrue(ins.is_installation(self.root))
        self.assertEqual(ins.uninstall(self.root).failed, [])

    def test_partial_downloads_and_unfinished_unpacking_are_removed(self):
        layout = self.installation()
        part = layout.engine / "model" / "x.gguf.part"
        part.write_bytes(b"half")
        ins.add_to_record(self.root, [part])
        scratch = layout.engine / "runtimes" / ".llama.extract-12"
        scratch.mkdir(parents=True)
        (scratch / "half.dll").write_bytes(b"half")
        self.assertEqual(ins.uninstall(self.root).kept, [])
        self.assertFalse(layout.engine.exists())

    def test_windows_leaves_its_running_files_to_a_script_that_names_each_one(self):
        self.installation()
        program = self.root / "program"
        result = ins.uninstall(self.root, in_use=lambda path: path.is_relative_to(program))
        self.assertTrue(ins.is_installation(self.root))
        self.assertEqual(result.deferred[-1].name, ins.MARKER)
        script = ins.cleanup_script(self.root, result.deferred, [self.top / "100% view"])
        removed = [line for line in script.splitlines() if line.startswith("rd /s")]
        self.assertEqual(len(removed), 1)  # only the temporary web view folder is recursive
        self.assertIn("100%% view", removed[0])
        self.assertIn(f'rd "{self.root}"', script)
        self.assertEqual(script.count("del /f /q"), len(result.deferred))

    def test_deleting_recordings_needs_the_typed_word(self):
        layout = self.installation()
        program = packaged.find_program(self.root / "a" / "b" / "c" / "d" / "python")
        bridge = setup.SetupBridge.__new__(setup.SetupBridge)
        bridge._mode, bridge._root, bridge._storage = "uninstall", self.root, None
        for word in ("", "delete", "yes"):
            with self.assertRaisesRegex(ValueError, "DELETE"):
                bridge.uninstall(True, word)
        self.assertTrue((layout.data / "input" / "talk.wav").is_file())
        self.assertIsNotNone(program)
        with (
            patch.object(machine, "own_processes", return_value=[]),
            patch.object(shortcuts, "remove_system_traces", return_value=[]),
            patch.object(setup, "_schedule_cleanup"),
        ):
            self.assertTrue(bridge.uninstall(True, "DELETE")["ok"])
        self.assertFalse(layout.data.exists())

    def test_shortcuts_are_removed_only_while_they_are_ours(self):
        mine = self.top / "SbobinAI.lnk"
        mine.write_bytes(b"shortcut")
        item = {"kind": "file", "path": str(mine), "sha256": sha256_file(mine)}
        mine.write_bytes(b"changed by the user")
        self.assertIsNone(shortcuts.remove_outside(item))
        self.assertTrue(mine.exists())
        letter = self.top / "letter.txt"
        letter.write_bytes(b"mine")
        for hostile in (
            {"kind": "file", "path": str(letter), "sha256": sha256_file(letter)},
            {"kind": "link", "path": str(letter), "target": str(letter)},
            {"kind": "trace", "path": str(letter)},
            {"kind": "unknown", "path": str(letter)},
        ):
            shortcuts.remove_outside(hostile)
        self.assertTrue(letter.exists())

    @unittest.skipIf(os.name == "nt", "symbolic links need a privilege on Windows")
    def test_a_desktop_link_is_made_once_and_never_replaces_a_file(self):
        target = self.root / "SbobinAI.app"
        items = shortcuts._desktop_link(target, self.top)
        self.assertEqual(shortcuts._desktop_link(target, self.top), items)
        self.assertIsNone(shortcuts.remove_outside(items[0]))
        self.assertFalse((self.top / "SbobinAI").is_symlink())
        (self.top / "SbobinAI").write_text("mine")
        with self.assertRaises(OSError):
            shortcuts._desktop_link(target, self.top)

    def test_system_traces_carry_our_exact_bundle_name(self):
        library = self.top / "Library"
        ours = library / "WebKit" / shortcuts.BUNDLE_ID
        other = library / "WebKit" / (shortcuts.BUNDLE_ID + ".other")
        for folder in (ours, other):
            folder.mkdir(parents=True)
            (folder / "x").write_text("x")
        shortcuts.remove_system_traces(self.top)
        self.assertEqual((ours.exists(), other.exists()), (False, True))


class TargetTests(Folder):
    def test_the_installer_never_takes_a_folder_with_other_files(self):
        home = self.top / "home"
        (home / "Documents").mkdir(parents=True)
        for folder in (home, home / "Documents", self.top, Path(self.top.anchor)):
            with self.assertRaises(ins.InstallationError):
                ins.check_target(folder, home)
        self.assertEqual(ins.check_target(home / "SbobinAI", home), "new")
        self.root.mkdir()
        self.assertEqual(ins.check_target(self.root), "new")
        (self.root / "letter.txt").write_text("mine")
        with self.assertRaisesRegex(ins.InstallationError, "other files"):
            ins.check_target(self.root)
        with self.assertRaises(ins.InstallationError):
            ins.check_target(Path("relative"))


class AdviceTests(unittest.TestCase):
    def advise(self, platform="windows-x64", memory=16, gpus=()):
        return installer.advise(
            installer.Machine(platform, "s", "p", 8, int(memory * GIB), 10**12, tuple(gpus))
        )

    def test_the_model_and_engine_follow_the_hardware(self):
        gpu = installer.Gpu
        for expected, backends, platform, memory, gpus in (
            (installer.QUALITY, ("metal",), "macos-arm64", 16, [gpu("M", "apple", None)]),
            (installer.LIGHT, ("metal",), "macos-arm64", 8, [gpu("M", "apple", None)]),
            (installer.QUALITY, ("cuda", "vulkan", "cpu"), "windows-x64", 16, [gpu("R", "nvidia", 7 * GIB)]),
            (installer.LIGHT, ("cuda", "vulkan", "cpu"), "windows-x64", 16, [gpu("R", "nvidia", GIB)]),
            (installer.QUALITY, ("vulkan", "cpu"), "windows-x64", 16,
             [gpu("AMD Radeon RX 7600", "amd", None)]),
            (installer.LIGHT, ("vulkan", "cpu"), "windows-x64", 16,
             [gpu("AMD Radeon(TM) Graphics", "amd", None)]),
            (installer.LIGHT, ("vulkan", "cpu"), "windows-x64", 16,
             [gpu("Intel(R) Iris(R) Xe Graphics", "intel", None)]),
            (installer.LIGHT, ("cpu",), "windows-x64", 16, []),
        ):  # fmt: skip
            with self.subTest(platform=platform, gpus=gpus, memory=memory):
                advice = self.advise(platform, memory, gpus)
                self.assertEqual((advice.profile, advice.backends), (expected, backends))
                self.assertIsNone(advice.blocked)

    def test_an_unsupported_system_is_told_before_any_download(self):
        self.assertIn("macos-x64", self.advise("macos-x64").blocked)


class PlanTests(Folder):
    def setUp(self):
        super().setUp()
        self.manifest = res.load_manifest(ROOT / "config" / "resources.json")

    def test_each_system_gets_only_its_own_parts(self):
        def ids(platform, backends, profile=installer.LIGHT):
            items = installer.build_items(self.manifest, profile, platform, backends, self.root)
            return {resource.id for item in items for resource in item.resources}

        mac = ids("macos-arm64", ("metal",))
        self.assertEqual(
            mac,
            {
                "qwen3-asr-0.6b-q8-gguf",
                "qwen3-asr-0.6b-mmproj-q8",
                "silero-vad-onnx",
                "llamacpp-b11389-macos-arm64-metal",
            },
        )
        nvidia = ids("windows-x64", ("cuda", "cpu"), installer.QUALITY)
        self.assertIn("llamacpp-b11193-win-cudart-13.4-x64", nvidia)
        self.assertIn("ffmpeg-8.1-win-x64-lgpl", nvidia)
        self.assertNotIn("llamacpp-b11389-win-x64-vulkan", nvidia)
        with self.assertRaises(ValueError):
            ids("macos-arm64", ("cuda",))

    def test_the_generated_configuration_is_private_and_follows_a_moved_folder(self):
        template = (ROOT / "config" / "config.example.toml").read_text(encoding="utf-8")
        for name in ("First", "Città 🎙 moved"):
            layout = ins.Layout(self.top / name)
            layout.settings.mkdir(parents=True)
            installer.write_settings(layout, profile=installer.LIGHT, port=18300, fallback=["cpu"])
            path = installer.write_config(layout, self.manifest, template, layout.root / "program")
            config = tomllib.loads(path.read_text(encoding="utf-8"))
            main, server = config["audio_transcript"], config["server"]
            self.assertEqual(server["port"], 18300)
            self.assertEqual(main["base_url"], "http://127.0.0.1:18300")
            self.assertEqual(server["fallback"], ["cpu"])
            self.assertEqual(main["model"], installer.LIGHT)
            for key in ("input_dir", "output_dir", "process_dir", "processed_dir", "ffmpeg"):
                self.assertTrue(Path(main[key]).is_relative_to(layout.root), key)
            from audio_transcript.config import load_config

            self.assertEqual(load_config(path).server.alias, installer.LIGHT)

    def test_the_port_stays_the_same_unless_it_is_taken(self):
        self.assertEqual(installer.choose_port({"port": 19000}, lambda port: True), 19000)
        self.assertEqual(
            installer.choose_port({"port": 19000}, lambda port: port != 19000), installer.FIRST_PORT
        )


class Publisher(http.server.BaseHTTPRequestHandler):
    """Serves ``files``; ``cuts`` drops the connection after that many bytes, once each."""

    files: dict[str, bytes] = {}
    cuts: dict[str, list[int]] = {}
    ranges: list[str] = []
    active = highest = 0
    lock = threading.Lock()
    gate = 0.0

    def do_GET(self):
        cls = type(self)
        with cls.lock:
            cls.active += 1
            cls.highest = max(cls.highest, cls.active)
        try:
            body = cls.files.get(self.path)
            if body is None:
                self.send_error(404)
                return
            start = 0
            if self.headers.get("Range"):
                cls.ranges.append(self.headers["Range"])
                start = int(self.headers["Range"][6:-1])
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(body) - start))
            self.end_headers()
            threading.Event().wait(cls.gate)
            pending = cls.cuts.get(self.path)
            stop = pending.pop(0) if pending else len(body)
            with contextlib.suppress(ConnectionError):  # the client stopped on purpose
                self.wfile.write(body[start:stop])
        finally:
            with cls.lock:
                cls.active -= 1

    def log_message(self, *args):
        pass


class DownloadTests(Folder):
    def setUp(self):
        super().setUp()

        class Handler(Publisher):
            files, cuts, ranges, lock = {}, {}, [], threading.Lock()

        self.site = Handler
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}"
        self.layout = self.installation()

    def item(self, name: str, body: bytes, kind="model", **values) -> installer.Item:
        self.site.files["/" + name] = body
        resource = res.Resource(
            id=name,
            kind=kind,
            platforms=("any",),
            url=f"{self.url}/{name}",
            revision="r1",
            sha256=values.pop("sha256", hashlib.sha256(body).hexdigest()),
            size_bytes=len(body),
            license="MIT",
            source="https://example.org",
            destination=values.pop("destination", f"models/{name}"),
            **values,
        )
        path = res.resource_path(self.layout.engine, resource)
        return installer.Item(name, name, (resource,), path)

    def downloads(self, *items) -> installer.Downloads:
        return installer.Downloads(
            self.layout,
            list(items),
            fetch=download_verified,
            hasher=sha256_file,
            sleep=lambda _: None,
        )

    def test_an_interrupted_download_resumes_where_it_stopped(self):
        body = os.urandom(3_000_000)
        item = self.item("m.gguf", body)
        self.site.cuts["/m.gguf"] = [1_200_000]
        self.assertTrue(self.downloads(item).run())
        self.assertEqual(item.path.read_bytes(), body)
        self.assertEqual(len(self.site.ranges), 1)
        self.assertNotEqual(self.site.ranges[0], "bytes=0-")

    def test_a_wrong_hash_installs_nothing_and_spares_the_other_files(self):
        bad = self.item("bad.gguf", b"tampered", sha256="0" * 64)
        good = self.item("good.gguf", b"good")
        downloads = self.downloads(bad, good)
        self.assertFalse(downloads.run())
        states = {view["id"]: view for view in (item.view() for item in downloads.items)}
        self.assertEqual(states["good.gguf"]["state"], "done")
        self.assertEqual(states["bad.gguf"]["state"], "failed")
        self.assertIn("SHA-256", states["bad.gguf"]["error"])
        self.assertFalse(bad.path.exists())
        self.assertEqual(list(bad.path.parent.glob("*.part")), [])

    def test_repair_replaces_a_damaged_file_and_keeps_a_good_one(self):
        first, second = self.item("a.gguf", b"aaaa"), self.item("b.gguf", b"bbbb")
        self.assertTrue(self.downloads(first, second).run())
        first.path.write_bytes(b"axxa")
        before = second.path.stat().st_mtime_ns
        self.assertTrue(self.downloads(first, second).run())
        self.assertEqual(first.path.read_bytes(), b"aaaa")
        self.assertEqual(second.path.stat().st_mtime_ns, before)

    def test_at_most_four_downloads_run_together(self):
        self.site.gate = 0.1
        items = [self.item(f"{n}.gguf", bytes([n]) * 10) for n in range(9)]
        self.assertTrue(self.downloads(*items).run())
        self.assertLessEqual(self.site.highest, 4)
        self.assertGreater(self.site.highest, 1)

    def test_stopping_keeps_the_partial_file_and_the_uninstaller_knows_it(self):
        body = os.urandom(6_000_000)
        item = self.item("m.gguf", body)
        downloads = self.downloads(item)

        def fetch(*args, progress, **values):
            def stop_soon(done, total, speed):
                downloads.cancel()
                progress(done, total, speed)

            download_verified(*args, progress=stop_soon, **values)

        downloads._fetch = fetch
        with self.assertRaises(installer.Cancelled):
            downloads.run()
        part = item.path.with_name("m.gguf.part")
        self.assertGreater(part.stat().st_size, 0)
        self.assertEqual(ins.uninstall(self.root).kept, [])
        self.assertFalse(part.exists())

    def archive(self, **files) -> bytes:
        path = self.top / "a.zip"
        with zipfile.ZipFile(path, "w") as bundle:
            for name, content in files.items():
                bundle.writestr(name.replace("__", "/").replace("_dot_", "."), content)
        return path.read_bytes()

    def test_two_archives_fill_one_engine_folder_and_are_fully_recorded(self):
        common = {"kind": "runtime", "backend": "cuda", "destination": "runtimes/cuda"}
        one = self.item("one.zip", self.archive(server_dot_exe="1"), **common)
        two = self.item("two.zip", self.archive(cublas_dot_dll="2"), **common)
        item = installer.Item("cuda", "cuda", (*one.resources, *two.resources), one.path)
        self.assertTrue(self.downloads(item).run())
        self.assertTrue(installer.archive_installed(item))
        self.assertTrue((item.path / "cublas.dll").is_file())
        self.assertFalse(installer.archive_installed(one))  # an incomplete set is not accepted
        self.assertEqual(ins.uninstall(self.root).kept, [])
        self.assertFalse(self.layout.engine.exists())

    def test_a_tool_archive_keeps_only_programs_and_licenses(self):
        body = self.archive(
            top__bin__ffmpeg_dot_exe="f", top__bin__ffplay_dot_exe="p", top__doc__x="d",
            top__LICENSE_dot_txt="l",
        )  # fmt: skip
        item = self.item("t.zip", body, kind="tool", install="zip", destination="tools/ffmpeg")
        self.assertTrue(self.downloads(item).run())
        files = {p.relative_to(item.path).as_posix() for p in ins.walk_files(item.path)}
        self.assertTrue({"bin/ffmpeg.exe", "LICENSE.txt"} <= files)
        self.assertFalse(any("ffplay" in name or "doc" in name for name in files))

    def test_a_missing_file_is_not_requested_again_and_again(self):
        with self.assertRaises(DownloadError) as caught:
            download_verified(f"{self.url}/none", self.top / "x", sha256="0" * 64, size_bytes=1)
        self.assertTrue(caught.exception.permanent)


class SessionCase(Folder):
    """A tiny program to install; the computer and the service checks are replaced."""

    def setUp(self):
        super().setUp()
        source = self.top / "download"
        (source / "program" / "python").mkdir(parents=True)
        (source / "program" / "python" / "python.exe").write_text("python")
        for name in ("SbobinAI.exe", "Uninstall SbobinAI.exe"):
            (source / "program" / name).write_text(name)
        self.program = setup.Program(
            source,
            (
                ("program", "program"),
                ("SbobinAI.exe", "program/SbobinAI.exe"),
                ("Uninstall SbobinAI.exe", "program/Uninstall SbobinAI.exe"),
            ),
            Path("program"),
            Path("program/python/python.exe"),
            "SbobinAI.exe",
        )
        environment = patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(setattr, tempfile, "tempdir", tempfile.tempdir)
        report = installer.Machine("macos-arm64", "s", "p", 8, 16 * GIB, 10**12)
        for target, values in (
            ("audio_transcript.adapters.machine.inspect_machine", {"return_value": report}),
            ("audio_transcript.adapters.machine.own_processes", {"return_value": []}),
            ("audio_transcript.desktop.setup_bridge.packaged_config", {"return_value": None}),
            ("audio_transcript.application.resources.current_platform",
             {"return_value": "macos-arm64"}),
        ):  # fmt: skip
            replacement = patch(target, **values)
            replacement.start()
            self.addCleanup(replacement.stop)

    def session(self, ok=True, fetch=None):
        def installed(url, destination, *, sha256, size_bytes, progress):
            raise DownloadError("offline", permanent=True)

        class Selection:
            fallback_used, backend, warning = False, "metal", None

        outcome = {"ok": ok, "sample": {"text": "hello"}, "selection": Selection}
        checks = patch.object(services, "check_services", return_value=outcome)
        checks.start()
        self.addCleanup(checks.stop)
        return setup.InstallSession(self.program, fetch=fetch or installed)


class SessionTests(SessionCase):
    def test_a_failed_download_leaves_an_installation_that_can_be_repaired(self):
        session = self.session()
        self.assertFalse(session.run(self.root, installer.LIGHT, make_shortcuts=False))
        self.assertEqual(session.phase, "failed")
        self.assertIs(ins.read_record(self.root)["complete"], False)
        self.assertEqual(ins.check_target(self.root), "repair")
        self.assertTrue((self.root / "SbobinAI.exe").is_file())

        with patch.object(installer.Downloads, "run", return_value=True):
            self.assertTrue(session.run(self.root, installer.LIGHT, make_shortcuts=False))
        self.assertIs(ins.read_record(self.root)["complete"], True)
        self.assertEqual(ins.uninstall(self.root).kept, [])
        self.assertEqual([path.name for path in self.root.iterdir()], [ins.DATA])

    def engines(self, broken):
        """A PC with an NVIDIA card; the engines in ``broken`` stop at their start."""
        session, tried = self.session(), []

        def check(*_args):
            layout = ins.Layout(self.root)
            name = installer.read_settings(layout)["fallback"][0]
            tried.append(name)
            selection = Mock(fallback_used=False, backend=name, warning=None)
            bad = name in broken
            return {
                "ok": not bad,
                "sample": None if bad else {"text": "hello"},
                "selection": selection,
                "failed_engine": name if bad else None,
            }

        advice = installer.Advice(installer.LIGHT, "", ("cuda", "vulkan", "cpu"))
        with (
            patch.object(services, "check_services", side_effect=check),
            patch.object(installer, "advise", return_value=advice),
            patch.object(session, "items", return_value=[]),
            patch.object(installer.Downloads, "run", return_value=True),
        ):
            done = session.run(self.root, installer.LIGHT, make_shortcuts=False)
        return session, done, tried

    def test_an_engine_that_does_not_start_is_replaced_by_the_next_one(self):
        session, done, tried = self.engines({"cuda"})
        self.assertTrue(done)
        self.assertEqual(tried, ["cuda", "vulkan"])
        settings = installer.read_settings(ins.Layout(self.root))
        self.assertEqual(settings["fallback"], ["vulkan", "cpu"])
        self.assertEqual(len(session.warnings), 1)
        self.assertIn("NVIDIA (CUDA)", session.warnings[0])

    def test_setup_fails_when_no_engine_starts(self):
        session, done, tried = self.engines({"cuda", "vulkan", "cpu"})
        self.assertFalse(done)
        self.assertEqual(tried, ["cuda", "vulkan", "cpu"])
        self.assertIn("check did not pass", session.error)

    def test_nothing_is_written_without_space_or_consent(self):
        session = self.session()
        with patch.object(installer, "required_bytes", return_value=10**15):
            self.assertFalse(session.run(self.root, installer.LIGHT))
        self.assertIn("space", session.error)
        self.assertFalse(self.root.exists())
        bridge = setup.SetupBridge(self.program)
        for consent in (False, None, "yes"):
            with self.assertRaises(ValueError):
                bridge.install(installer.LIGHT, consent, False)

    def test_the_app_finds_only_private_tools_first(self):
        with patch.dict(os.environ, {"PYTHONPATH": "x", "LLAMA_ARG_HOST": "0.0.0.0"}):
            setup.clean_environment()
            self.assertNotIn("PYTHONPATH", os.environ)
            self.assertNotIn("LLAMA_ARG_HOST", os.environ)
        layout = ins.Layout(self.root)
        values = setup.app_environment(layout, self.program.installed(self.root))
        folders = values["PATH"].split(os.pathsep)
        self.assertTrue(all(Path(folder).is_relative_to(self.root) for folder in folders[:2]))
        self.assertFalse(any("homebrew" in folder or "/usr/local" in folder for folder in folders))
        for name in ("TMPDIR", "TEMP", "TMP", "CUDA_CACHE_PATH", "LLAMA_CACHE"):
            self.assertTrue(Path(values[name]).is_relative_to(layout.cache), name)


class ConsentTests(SessionCase):
    """The button is the consent; the recommended model is chosen; no surprise windows."""

    def page(self, name):
        folder = ROOT / "src" / "audio_transcript" / "desktop" / "assets"
        return (folder / name).read_text(encoding="utf-8")

    def test_opening_the_page_and_reading_the_plan_download_nothing(self):
        fetched = []
        bridge = setup.SetupBridge(self.program)
        bridge._session = self.session(fetch=lambda *args, **values: fetched.append(args))
        bridge._folder = self.root
        start = bridge.start()
        self.assertEqual(start["recommended"], start["quality"])
        self.assertIsNone(start["chosen"])  # nothing overrides the recommendation
        plan = bridge.plan(start["recommended"])
        self.assertGreater(plan["download_bytes"], 2e9)
        self.assertTrue(all(item["license"] and item["source"] for item in plan["items"]))
        self.assertEqual((fetched, self.root.exists()), ([], False))

    def test_a_plan_with_every_file_present_has_nothing_to_download(self):
        session = self.session()
        with patch.object(installer, "remaining_bytes", return_value=0):
            self.assertEqual(session.plan(self.root, installer.LIGHT)["download_bytes"], 0)
        script = self.page("setup.js")
        self.assertIn("here ? 'Check and install' : `Download and install (", script)

    def test_the_page_has_no_consent_box_and_explains_a_disabled_button(self):
        html, script = self.page("setup.html"), self.page("setup.js")
        self.assertNotIn('type="checkbox" id="consent', html)
        self.assertIn("By continuing you download these files from their publishers and", script)
        self.assertIn("$('install').disabled = !data.enough_space;", script)
        for reason in ("why-options", "why-install", "why-remove"):
            self.assertIn(f'id="{reason}"', html)
            self.assertIn(f"$('{reason}').textContent", script)
        self.assertIn('<input type="checkbox" id="delete-data">', html)  # never ticked for you

    def test_only_publishers_of_our_downloads_can_be_opened(self):
        bridge = setup.SetupBridge(self.program)
        with patch.object(setup, "open_page") as opened:
            bridge.open_source(bridge._session.manifest.resources["silero-vad-onnx"].source)
            for address in ("https://example.com", "file:///etc/passwd", ""):
                with self.assertRaises(ValueError):
                    bridge.open_source(address)
        opened.assert_called_once()

    def test_no_window_never_opens_a_window(self):
        with patch.object(packaged, "setup_window") as window, patch.object(packaged, "open_app"):
            with patch.object(packaged, "find_program", return_value=self.program):
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(packaged.main(["--repair", "--no-window"]), 1)
                    with self.assertRaises(SystemExit):
                        packaged.parse(["--no-window"])
        window.assert_not_called()

    def test_a_repair_without_a_window_keeps_the_chosen_model(self):
        layout = self.installation()
        installer.write_settings(layout, profile=installer.LIGHT)
        program = setup.Program(self.root, (), Path("program"), Path("program/python"), "x")
        with (
            patch.object(packaged, "setup_window") as window,
            patch.object(packaged, "find_program", return_value=program),
            patch.object(packaged, "install_here", return_value=0) as install,
        ):
            self.assertEqual(packaged.run(["--repair", "--no-window", "--yes"], self.root), 0)
        window.assert_not_called()
        args = install.call_args.args[1]
        self.assertEqual((args.model, args.folder, args.yes), ("light", str(self.root), True))


class TransitionTests(SessionCase):
    """From setup to the installed app; small scripts stand in for the app and pywebview."""

    def setUp(self):
        super().setUp()
        self.layout = ins.Layout(self.root)
        self.layout.cache.mkdir(parents=True)

    def open(self, code: str, wait=20.0):
        """Start ``code`` instead of the app; it can use layout, token, packaged, time and sys."""
        before = (
            "import sys, time; from pathlib import Path\n"
            "from audio_transcript.desktop import packaged\n"
            "from audio_transcript.application.installation import Layout\n"
            "layout, token = Layout(Path(sys.argv[1])), sys.argv[2]\n"
        )

        def start(*args, _popen=subprocess.Popen, **kwargs):
            process = _popen(*args, **kwargs)
            # Windows cannot remove the test folder while it is the working folder of a process.
            self.addCleanup(process.wait, 30)
            return process

        with patch.object(packaged.subprocess, "Popen", start):
            packaged.open_installed(
                self.root,
                wait=wait,
                command=lambda folder, token: [sys.executable, "-c", before + code, folder, token],
            )

    def source_path(self):
        return patch.dict(os.environ, {"PYTHONPATH": str(ROOT / "src")})

    def test_setup_waits_until_the_app_shows_its_page(self):
        with self.source_path():
            started = time.monotonic()
            self.open("time.sleep(1); packaged.report_start(layout, token); time.sleep(1)")
        self.assertGreater(time.monotonic() - started, 1)
        self.assertEqual(list(self.layout.cache.iterdir()), [])  # the signal is cleaned up

    def test_a_failed_start_is_reported_and_setup_stays_open(self):
        bridge = setup.SetupBridge(self.program, on_ready=lambda folder: self.open(self.code))
        bridge._session.phase = "done"
        closed = []
        bridge._window = Mock(destroy=lambda: closed.append(1))
        for self.code, message in (
            ("packaged.report_start(layout, token, 'no engine')", "no engine"),
            ("sys.exit(3)", "code 3"),
        ):
            with self.source_path(), self.assertRaisesRegex(RuntimeError, message):
                bridge.open_app()
        with self.source_path(), self.assertRaisesRegex(RuntimeError, "did not answer"):
            self.open("time.sleep(1.5)", wait=0.5)
        time.sleep(0.4)
        self.assertEqual(closed, [])
        self.code = "packaged.report_start(layout, token)"
        with self.source_path():
            self.assertEqual(bridge.open_app(), {"closing": True})
        time.sleep(0.5)
        self.assertEqual(closed, [1])

    def test_the_setup_process_ends_although_a_page_call_never_returns(self):
        code = """
import sys, threading, types
class Event:
    def __iadd__(self, handler): return self
window = types.SimpleNamespace(events=types.SimpleNamespace(closing=Event()))
fake = types.ModuleType("webview")
fake.create_window = lambda *a, **k: window
def start(**k): threading.Thread(target=threading.Event().wait).start()  # stuck, not a daemon
fake.start = start
sys.modules["webview"] = fake
from pathlib import Path
from audio_transcript.desktop import packaged, setup_bridge as setup
packaged.web_view_ready = packaged.visual_cpp_ready = lambda: True
packaged.setup_window(setup.Program(Path("/x"), (), Path("p"), Path("q"), "x"), "install", None)
"""
        with self.source_path():
            done = subprocess.run([sys.executable, "-c", code], timeout=30, capture_output=True)
        self.assertEqual((done.returncode, done.stderr), (0, b""))

    def test_the_app_reports_a_start_only_inside_its_own_cache(self):
        for token in ("../x", "", "Z" * 32, "a" * 31):
            with self.assertRaises(ValueError):
                packaged.start_signal(self.layout, token)

    def test_a_temporary_folder_is_refused_by_the_window_and_the_terminal(self):
        inside = ins.in_temporary_folder
        self.assertTrue(inside(self.root))
        self.assertTrue(inside(self.top / "t" / "SbobinAI", {"TEMP": str(self.top / "t")}))
        self.assertFalse(inside(Path.home() / "SbobinAI", {}))
        self.assertFalse(inside(Path.home() / "tmp" / "SbobinAI", {}))
        bridge = setup.SetupBridge(self.program)
        bridge._folder = self.root
        with self.assertRaisesRegex(ins.InstallationError, "temporary"):
            bridge.install(installer.LIGHT, True, False)
        args = packaged.parse(["--install", "--folder", str(self.root), "--yes"])
        with self.assertRaisesRegex(ins.InstallationError, "temporary"):
            packaged.install_here(self.program, args)

    def test_an_unfinished_installation_does_not_replace_the_recommendation(self):
        self.root = self.top / "half"
        layout = self.installation()
        installer.write_settings(layout, profile=installer.LIGHT)
        bridge = setup.SetupBridge(self.program, root=layout.root)
        self.assertIsNone(bridge.start()["chosen"])
        ins.add_to_record(layout.root, complete=True)
        self.assertEqual(bridge.start()["chosen"], installer.LIGHT)

    def test_the_last_page_says_what_to_do_next(self):
        html, script = self.page("setup.html"), self.page("setup.js")
        self.assertIn("SbobinAI is installed.", html)
        self.assertIn("Open it from the Desktop icon", script)
        for name in ("open", "done-close", "done-folder"):
            self.assertIn(f'id="{name}"', html)

    page = ConsentTests.page


class LocationTests(Folder):
    def setUp(self):
        super().setUp()
        self.home, self.applications = self.top / "home", self.top / "Applications"
        self.home.mkdir()
        self.applications.mkdir()

    def default(self, platform="darwin", **values):
        return locations.default_folder(platform, self.home, self.applications, values)

    def test_the_default_is_the_applications_folder_or_the_private_one(self):
        shared, own = self.applications / "SbobinAI", self.home / "Applications" / "SbobinAI"
        self.assertEqual(self.default(), shared)
        with patch.object(locations.os, "access", return_value=False):
            self.assertEqual(self.default(), own)
        shared.mkdir()
        (shared / "unknown.txt").write_text("not ours")
        self.assertEqual(self.default(), own)  # never merged into an unknown folder
        self.assertNotIn(self.home / "SbobinAI", {shared, own})

    def test_an_existing_installation_is_continued_unless_another_user_owns_it(self):
        self.root = self.applications / "SbobinAI"
        self.installation()
        self.assertEqual(self.default(), self.root)
        with patch.object(locations, "owned_by_user", return_value=False):
            self.assertEqual(self.default(), self.home / "Applications" / "SbobinAI")
            with patch.object(locations, "in_temporary_folder", return_value=False):
                with self.assertRaisesRegex(ins.InstallationError, "another account"):
                    locations.refuse_unsuitable(self.root)

    def test_the_windows_default_is_a_visible_folder_of_the_user(self):
        local = self.top / "Local"
        visible = self.home / "SbobinAI"
        self.assertEqual(self.default("win32", LOCALAPPDATA=str(local)), visible)
        self.assertEqual(self.default("win32"), visible)
        # What an earlier version left in its hidden default is continued there.
        old = local / "Programs" / "SbobinAI"
        old.mkdir(parents=True)
        self.assertEqual(self.default("win32", LOCALAPPDATA=str(local)), visible)
        (old / "data" / "input").mkdir(parents=True)
        self.assertEqual(self.default("win32", LOCALAPPDATA=str(local)), old)

    @unittest.skipUnless(hasattr(os, "getuid"), "Windows rights have their own test below")
    def test_the_folder_is_private_before_anything_is_written(self):
        folder = self.applications / "SbobinAI"
        locations.make_private(folder)
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        folder.chmod(0o755)  # made by an earlier version
        locations.make_private(folder)
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        with patch.object(Path, "chmod"):  # a disk without permissions
            folder.chmod(0o755)
            os.chmod(folder, 0o755)
            with self.assertRaisesRegex(ins.InstallationError, "private"):
                locations.make_private(folder)
        with patch.object(locations, "owned_by_user", return_value=False):
            with self.assertRaisesRegex(ins.InstallationError, "another account"):
                locations.make_private(folder)

    def test_windows_rights_name_the_user_even_when_setup_runs_as_administrator(self):
        who = Mock(stdout='"pc\\anna","S-1-5-21-1-2-3-1001"\n')
        with patch.object(locations.subprocess, "run", side_effect=[who, Mock()]) as run:
            locations.grant_to_user(Path("folder"))
        self.assertEqual(
            run.call_args_list[1].args[0],
            ["icacls", "folder", "/grant", "*S-1-5-21-1-2-3-1001:(OI)(CI)F"],
        )
        with patch.object(locations.subprocess, "run", return_value=Mock(stdout="")):
            with self.assertRaisesRegex(ins.InstallationError, "which account"):
                locations.grant_to_user(Path("folder"))

    def test_disk_images_and_translocated_copies_are_refused(self):
        moved = Path("/private/var/folders/x/T/AppTranslocation/1/d/SbobinAI")
        with self.assertRaisesRegex(ins.InstallationError, "macOS"):
            locations.refuse_unsuitable(moved)
        if hasattr(os, "statvfs"):
            with (
                patch.object(locations, "in_temporary_folder", return_value=False),
                patch.object(locations.os, "statvfs", return_value=Mock(f_flag=os.ST_RDONLY)),
                self.assertRaisesRegex(ins.InstallationError, "disk image"),
            ):
                locations.refuse_unsuitable(self.root)

    def test_synced_folders_get_a_warning(self):
        home, synced = self.home, locations.is_synced
        for folder in ("Documents/SbobinAI", "Desktop/S", "Library/Mobile Documents/x",
                       "Library/CloudStorage/OneDrive-Personal/S", "Dropbox/S"):  # fmt: skip
            self.assertTrue(synced(home / folder, home, {}), folder)
        self.assertTrue(synced(self.top / "o" / "S", home, {"OneDrive": str(self.top / "o")}))
        self.assertFalse(synced(self.applications / "SbobinAI", home, {}))

    def test_a_picked_folder_gets_its_own_subfolder(self):
        self.assertEqual(locations.chosen_folder(self.top), self.top / "SbobinAI")
        empty = self.top / "empty"
        empty.mkdir()
        self.assertEqual(locations.chosen_folder(empty), empty / "SbobinAI")
        self.root = self.top / "Mine"
        self.installation()
        self.assertEqual(locations.chosen_folder(self.root), self.root)


class EndingTests(unittest.TestCase):
    """Real processes; no window."""

    def end(self, code: str):
        started = time.monotonic()
        done = subprocess.run(
            [sys.executable, "-c", "from audio_transcript.desktop.ending import *\n" + code],
            timeout=30,
            capture_output=True,
            text=True,
            env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
        )
        return done.returncode, done.stdout.strip(), time.monotonic() - started

    def test_a_thread_that_waits_for_a_closed_page_does_not_hold_the_process(self):
        stuck = "threading.Thread(target=threading.Semaphore(0).acquire).start()\n"
        code, output, seconds = self.end(stuck + "print('cleaned'); sys.exit(end_process(3))")
        self.assertEqual((code, output), (3, "cleaned"))
        self.assertLess(seconds, 10)

    def test_a_short_thread_can_finish(self):
        short = "threading.Thread(target=lambda: (time.sleep(.3), print('saved'))).start()\n"
        code, output, _ = self.end(short + "sys.exit(end_process(0))")
        self.assertEqual((code, output), (0, "saved"))

    def test_every_window_path_uses_it(self):
        folder = ROOT / "src" / "audio_transcript" / "desktop"
        text = (folder / "packaged.py").read_text(encoding="utf-8")
        self.assertEqual(text.count("return end_process("), 2)  # setup and uninstall; the app
        self.assertIn(
            "end_process(open_window(", (folder / "__main__.py").read_text(encoding="utf-8")
        )


class AboutTests(unittest.TestCase):
    def test_license_and_author_come_only_from_the_project_files(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        facts = about.facts()
        self.assertEqual(facts["license"], project["license"])
        self.assertEqual(facts["copyright"], "© 2026 " + project["authors"][0]["name"])
        self.assertEqual(facts["project"], project["urls"]["Repository"])
        self.assertEqual(sorted(project["license-files"]), sorted(about.LICENSE_FILES))
        for name in about.LICENSE_FILES:
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn(text, about.license_text())
            self.assertNotIn("{{", text)
        self.assertEqual(
            facts["license_name"].replace(" License ", " ").replace(" ", "-"),
            "PolyForm-Noncommercial-1.0.0",
        )
        self.assertEqual(project["license"], "PolyForm-Noncommercial-1.0.0")
        terms = (ROOT / "LICENSE.md").read_text(encoding="utf-8").encode("utf-8")
        official = "c0ea4a896d2c8c394b29f9427589996db826cd501c512279ff0ed3ef48fabbe5"
        self.assertEqual(hashlib.sha256(terms).hexdigest(), official)  # never edited
        self.assertIn("Required Notice: Copyright", about.license_file("NOTICE.md"))
        self.assertNotIn("@", json.dumps(facts))
        sources = [*(ROOT / "src").rglob("*.py"), *(ROOT / "packaging").iterdir()]
        sources += (ROOT / "src" / "audio_transcript" / "desktop" / "assets").glob("*.[hj]*")
        for path in sources:
            if path.is_file():
                self.assertNotIn("AGPL", path.read_text(encoding="utf-8"), path.name)

    def test_a_package_reads_the_metadata_it_ships(self):
        with tempfile.TemporaryDirectory() as folder:
            info = Path(folder) / "sbobinai-1.dist-info"
            (info / "licenses").mkdir(parents=True)
            (info / "licenses" / "LICENSE.md").write_text("# A License 1\n\nthe text\n")
            (info / "licenses" / "NOTICE.md").write_text("the notice\n")
            (info / "licenses" / "LICENSING.md").write_text("il testo\n")
            (info / "METADATA").write_text(
                "Metadata-Version: 2.4\nName: sbobinai\nVersion: 1\nAuthor: A B\n"
                "License-Expression: X-1\nProject-URL: Repository, https://example.org/p\n"
            )
            found = Distribution.at(info)
            with (
                patch.object(about, "project_table", return_value=None),
                patch.object(about.metadata, "distribution", return_value=found),
                patch.object(about.metadata, "metadata", return_value=found.metadata),
            ):
                facts = about.facts()
                self.assertEqual((facts["license"], facts["copyright"]), ("X-1", "© 2026 A B"))
                self.assertEqual(facts["project"], "https://example.org/p")
                self.assertEqual(facts["license_name"], "A License 1")
                self.assertIn("the text", about.license_text())
                self.assertIn("il testo", about.license_text())

    def test_only_web_addresses_are_opened(self):
        with patch.object(about.subprocess, "Popen") as run:
            for address in ("file:///x", "javascript:1", "http://example.org", "/bin/sh"):
                with self.assertRaises(ValueError):
                    about.open_page(address)
        run.assert_not_called()


class PrivacyTests(unittest.TestCase):
    def test_onnxruntime_telemetry_is_off_before_the_library_can_load(self):
        self.assertEqual(os.environ["ORT_DISABLE_TELEMETRY"], "1")
        text = Path(vad.__file__).read_text(encoding="utf-8")
        self.assertLess(text.index("ORT_DISABLE_TELEMETRY"), text.index("import onnxruntime"))
        for path in (ROOT / "src").rglob("*.py"):
            if path != Path(vad.__file__):
                self.assertNotIn("import onnxruntime", path.read_text(encoding="utf-8"), path.name)

    def test_the_pages_load_nothing_from_the_network(self):
        assets = ROOT / "src" / "audio_transcript" / "desktop" / "assets"
        for path in assets.iterdir():
            if path.suffix in {".html", ".css", ".js", ".svg"}:
                text = path.read_text(encoding="utf-8").replace("http://www.w3.org/", "")
                self.assertNotRegex(text, r"https?://", path.name)


if __name__ == "__main__":
    unittest.main()
