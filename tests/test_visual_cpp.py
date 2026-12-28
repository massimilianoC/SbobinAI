"""The Windows package does not add the Microsoft Visual C++ runtime: setup asks for it."""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from xml.etree import ElementTree

from audio_transcript.adapters import machine
from audio_transcript.desktop import packaged
from tests.test_installer import SessionCase

ROOT = Path(__file__).resolve().parents[1]
NATIVE = r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"
WOW = r"SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"


def registry(keys):
    """A stand-in for winreg with only the given keys."""

    def open_key(_hive, path):
        if path not in keys:
            raise OSError(path)
        return contextlib.nullcontext(keys[path])

    def value(key, name):
        if name not in key:
            raise OSError(name)
        return key[name], 4

    return types.SimpleNamespace(HKEY_LOCAL_MACHINE=1, OpenKey=open_key, QueryValueEx=value)


def runtime(major, minor, installed=1):
    return {"Installed": installed, "Major": major, "Minor": minor}


class DetectionTests(unittest.TestCase):
    def version(self, keys):
        with patch.dict(sys.modules, winreg=registry(keys)), patch.object(sys, "platform", "win32"):
            return machine.visual_cpp_version()

    def test_the_installed_version_is_read_from_the_registry(self):
        self.assertIsNone(self.version({}))
        self.assertIsNone(self.version({NATIVE: runtime(14, 52, installed=0)}))
        self.assertIsNone(self.version({NATIVE: {"Installed": 1}}))
        self.assertEqual(self.version({WOW: runtime(14, 44)}), (14, 44))
        both = {NATIVE: runtime(14, 52), WOW: runtime(14, 44)}
        self.assertEqual(self.version(both), (14, 52))

    def problem(self, version, platform="win32"):
        with (
            patch.object(machine, "visual_cpp_version", return_value=version),
            patch.object(sys, "platform", platform),
        ):
            return packaged.visual_cpp_problem()

    def test_only_a_missing_or_old_runtime_is_a_problem(self):
        self.assertIn("it is missing", self.problem(None))
        self.assertIn("version 14.44 is installed", self.problem((14, 44)))
        for version in ((14, 51), (14, 52), (15, 0)):
            self.assertIsNone(self.problem(version))
        self.assertIsNone(self.problem(None, "darwin"))

    def test_the_official_page_opens_after_the_message(self):
        calls = Mock()
        with (
            patch.object(packaged, "visual_cpp_problem", side_effect=["Missing.", None]),
            patch.object(packaged, "show_message", calls.message),
            patch.object(packaged.os, "startfile", calls.page, create=True),
        ):
            self.assertFalse(packaged.visual_cpp_ready())
            self.assertTrue(packaged.visual_cpp_ready())
        self.assertEqual([call[0] for call in calls.mock_calls], ["message", "page"])
        calls.page.assert_called_once_with(packaged.VISUAL_CPP_PAGE)
        self.assertTrue(packaged.VISUAL_CPP_PAGE.startswith("https://learn.microsoft.com/"))


class SetupTests(SessionCase):
    def test_nothing_is_installed_without_the_runtime(self):
        args = ["--install", "--allow-temporary", "--folder", str(self.root), "--accept-license"]
        with (
            patch.object(packaged.setup, "InstallSession", return_value=self.session()),
            patch.object(packaged, "visual_cpp_problem", return_value="It is missing."),
            contextlib.redirect_stdout(io.StringIO()) as shown,
        ):
            self.assertEqual(packaged.install_here(self.program, packaged.parse(args)), 2)
            self.assertEqual(
                packaged.install_here(self.program, packaged.parse([*args, "--yes"])), 1
            )
        self.assertIn(packaged.VISUAL_CPP_PAGE, shown.getvalue())
        self.assertFalse(self.root.exists())

    def test_windows_stay_closed_without_the_runtime_but_uninstall_works(self):
        web = types.SimpleNamespace(create_window=Mock(side_effect=InterruptedError))
        with (
            patch.dict(sys.modules, webview=web),
            patch.object(packaged, "web_view_ready", return_value=True),
            patch.object(packaged, "visual_cpp_ready", return_value=False),
            patch.object(packaged, "prepare_app", side_effect=AssertionError),
        ):
            self.assertEqual(packaged.setup_window(self.program, "install", None), 1)
            self.assertEqual(packaged.open_app(self.program, None), 1)
            web.create_window.assert_not_called()
            with self.assertRaises(InterruptedError):  # the window was requested
                packaged.setup_window(self.program, "uninstall", self.root)


class PackageTests(unittest.TestCase):
    def test_the_build_refuses_runtime_files_of_our_own(self):
        spec = importlib.util.spec_from_file_location("package_build", ROOT / "packaging/build.py")
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        with tempfile.TemporaryDirectory() as folder:
            python = Path(folder)
            for name in ("vcruntime140.dll", "vcruntime140_1.dll", "python314.dll"):
                (python / name).parent.mkdir(parents=True, exist_ok=True)
                (python / name).touch()
            build.refuse_added_runtime(python)
            private = "Lib/site-packages/numpy.libs/msvcp140-" + "a" * 32 + ".dll"
            (python / private).parent.mkdir(parents=True, exist_ok=True)
            for name in ("msvcp140.dll", "vcruntime140_threads.dll", "Lib/concrt140.dll", private):
                (python / name).touch()
                with self.assertRaises(SystemExit):
                    build.refuse_added_runtime(python)
                (python / name).unlink()
        sources = json.loads((ROOT / "packaging/sources.json").read_text(encoding="utf-8"))
        names = [item["file"] for item in sources["windows-x64"]["wheels"]]
        self.assertFalse([name for name in names if "msvc" in name])


class DownloadedPackageTests(unittest.TestCase):
    def test_net_may_load_libraries_marked_as_downloaded(self):
        spec = importlib.util.spec_from_file_location("build", ROOT / "packaging/build.py")
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        with tempfile.TemporaryDirectory() as directory:
            python = Path(directory)
            with self.assertRaises(SystemExit):
                build.allow_downloaded_libraries(python)
            for name in ("python.exe", "pythonw.exe"):
                (python / name).touch()
            build.allow_downloaded_libraries(python)
            for name in ("python.exe", "pythonw.exe"):
                tree = ElementTree.parse(python / f"{name}.config")
                setting = tree.find("runtime/loadFromRemoteSources")
                self.assertEqual(setting.get("enabled"), "true")


if __name__ == "__main__":
    unittest.main()
