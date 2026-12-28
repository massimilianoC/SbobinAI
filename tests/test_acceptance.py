"""The license is accepted before the first use, from the text in the files of this version."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audio_transcript.application import installation as ins
from audio_transcript.application import installer
from audio_transcript.desktop import about, acceptance, packaged
from audio_transcript.desktop import setup_bridge as setup
from audio_transcript.desktop.bridge import DesktopBridge
from tests.test_installer import SessionCase

ASSETS = Path(about.__file__).with_name("assets")


def changed_text():
    """The same version with an edited license file, as after the final approval."""
    original = about.license_file
    return patch.object(about, "license_file", lambda name: original(name) + "\nA new rule.\n")


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def test_only_a_new_text_asks_again(self):
        self.assertFalse(acceptance.accepted(self.folder))
        acceptance.record(self.folder)
        self.assertTrue(acceptance.accepted(self.folder))
        original = about.license_file
        with patch.object(about, "license_file", lambda n: original(n).replace("\n", "\r\n")):
            self.assertTrue(acceptance.accepted(self.folder))
        with changed_text():
            self.assertFalse(acceptance.accepted(self.folder))
            self.assertIn("A new rule.", acceptance.view(True)["text"])

    def test_the_english_terms_come_with_the_italian_summary(self):
        shown = acceptance.view(True)
        self.assertIn(about.license_file("LICENSE.md").strip(), shown["text"])
        self.assertIn("Required Notice: Copyright", shown["text"])
        rows = [item for item in shown["summary"] if isinstance(item, list)]
        self.assertGreater(len(rows), 3)
        self.assertEqual({len(row) for row in rows}, {2})
        self.assertIn("gratis", str(rows))
        self.assertNotIn("Individuals", str(shown["summary"]))  # Italian only
        original = about.license_file
        with patch.object(
            about, "license_file", lambda n: original(n) + ("x" if n == "LICENSING.md" else "")
        ):
            self.assertEqual(shown["sha256"], acceptance.fingerprint())  # a summary is not terms

    def test_a_damaged_answer_is_no_answer(self):
        for text in ("", "[]", "{}", '{"sha256": null}'):
            (self.folder / acceptance.FILE).write_text(text)
            self.assertFalse(acceptance.accepted(self.folder), text)

    def test_the_answer_holds_no_personal_data(self):
        acceptance.record(self.folder)
        data = json.loads((self.folder / acceptance.FILE).read_text())
        self.assertEqual(set(data), {"license", "sha256", "app_version", "accepted_at"})
        self.assertEqual([path.name for path in self.folder.iterdir()], [acceptance.FILE])

    def test_the_terminal_needs_an_explicit_yes(self):
        def no_terminal(_question):
            raise EOFError

        with contextlib.redirect_stdout(io.StringIO()) as shown:
            for question in (lambda _q: "", lambda _q: "n", no_terminal):
                self.assertFalse(acceptance.ask(self.folder, False, question))
            self.assertFalse(acceptance.accepted(self.folder))
            self.assertTrue(acceptance.ask(self.folder, False, lambda _q: "Sì"))
        self.assertIn("PolyForm Noncommercial License 1.0.0", shown.getvalue())
        self.assertTrue(acceptance.ask(self.folder, False, no_terminal))  # not asked twice

    def test_the_app_starts_no_work_before_the_answer(self):
        config = self.folder / "config.toml"
        config.write_text('backend = "mock"\nvad = "none"\n', encoding="utf-8")
        bridge = DesktopBridge(config)
        state = bridge.license_state()
        self.assertEqual(state["needed"], True)
        with self.assertRaises(acceptance.LicenseNotAccepted):
            bridge.start({})
        with self.assertRaises(ValueError):
            bridge.accept_license("another text")
        bridge.accept_license(state["sha256"])
        self.assertFalse(bridge.license_state()["needed"])
        with self.assertRaisesRegex(ValueError, "Choose a recording"):
            bridge.start({})

    def test_both_pages_ask_with_the_same_dialog(self):
        for name in ("index.html", "setup.html"):
            html = (ASSETS / name).read_text(encoding="utf-8")
            self.assertIn('<script defer src="acceptance.js">', html)
            for part in ("license-gate", "gate-summary", "gate-text", "gate-decline"):
                self.assertIn(f'id="{part}"', html)
            self.assertNotIn("PolyForm", html)  # the text is in the files


class SetupAcceptanceTests(SessionCase):
    def test_setup_installs_only_after_the_answer_and_the_app_does_not_ask_again(self):
        bridge = setup.SetupBridge(self.program)
        bridge._folder, bridge._session = self.root, self.session()
        with patch.object(setup.locations, "refuse_unsuitable"):
            with self.assertRaises(acceptance.LicenseNotAccepted):
                bridge.install(installer.LIGHT, True, False)
            self.assertFalse(self.root.exists())
            bridge.accept_license(bridge.license_state()["sha256"])
            self.assertFalse(bridge.license_state()["needed"])
            with patch.object(installer.Downloads, "run", return_value=True):
                bridge.install(installer.LIGHT, True, False)
                bridge.wait()
        self.assertEqual(bridge.status()["phase"], "done", bridge.status()["error"])
        layout = ins.Layout(self.root)
        self.assertEqual(layout.config.parent, layout.settings)  # where the app looks
        self.assertTrue(acceptance.accepted(layout.settings))
        repair = setup.SetupBridge(self.program, root=self.root)
        self.assertFalse(repair.license_state()["needed"])
        with changed_text():
            self.assertTrue(repair.license_state()["needed"])
        self.assertEqual(ins.uninstall(self.root).kept, [])
        self.assertFalse(layout.settings.exists())

    def test_removing_the_program_never_needs_the_license(self):
        layout = self.installation()
        bridge = setup.SetupBridge(self.program, "uninstall", layout.root)
        self.assertFalse(bridge.license_state()["needed"])

    def test_the_terminal_installation_needs_its_own_option(self):
        common = ["--install", "--allow-temporary", "--folder", str(self.root), "--yes"]
        with (
            patch.object(packaged.setup, "InstallSession", return_value=self.session()),
            patch.object(installer.Downloads, "run", return_value=True),
            contextlib.redirect_stdout(io.StringIO()) as shown,
        ):
            self.assertEqual(packaged.install_here(self.program, packaged.parse(common)), 2)
            self.assertFalse(self.root.exists())
            self.assertIn("--accept-license", shown.getvalue())
            accepted = packaged.parse([*common, "--accept-license"])
            self.assertEqual(packaged.install_here(self.program, accepted), 0)
            self.assertEqual(packaged.install_here(self.program, packaged.parse(common)), 0)

    def test_the_summary_is_plain_text_and_covers_self_installed_commercial_use(self):
        summary = acceptance.italian_summary()
        text = json.dumps(summary, ensure_ascii=False)
        self.assertNotIn("**", text)
        self.assertTrue(summary[0].startswith("In un contesto commerciale serve sempre"))
        self.assertIn("anche con installazione fai da te", text)
        self.assertNotIn("per chi fa da sé", text)


if __name__ == "__main__":
    unittest.main()
