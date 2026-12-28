"""The skill for AI agents: where it goes, what it never touches, and the quick start."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audio_transcript import cli, climan
from audio_transcript.application import agent_skills
from audio_transcript.application.installation import Layout
from audio_transcript.desktop import acceptance, packaged, services
from audio_transcript.desktop import setup_bridge as setup
from audio_transcript.desktop.bridge import DesktopBridge

COMMAND = '"/Apps/Sbobin AI/sbobinai"'


class Home(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()

    def agents(self, *names):
        for name in names:
            (self.home / name).mkdir()


class SkillTests(Home):
    def test_only_agents_that_are_here_get_the_skill(self):
        self.assertEqual(agent_skills.install(COMMAND, "text", self.home), [])
        self.assertEqual(list(self.home.iterdir()), [])
        self.agents(".claude", ".codex", ".gemini")
        result = agent_skills.install(COMMAND, "text", self.home)
        self.assertEqual({item["state"] for item in result}, {"installed"})
        for folder in (".claude/skills", ".agents/skills", ".gemini/config/skills"):
            self.assertTrue((self.home / folder / "sbobinai" / "SKILL.md").is_file(), folder)

    def test_a_skill_of_someone_else_is_never_touched(self):
        self.agents(".claude", ".codex")
        own = self.home / ".claude/skills/sbobinai/SKILL.md"
        own.parent.mkdir(parents=True)
        own.write_text("mine")
        states = [i["state"] for i in agent_skills.install(COMMAND, "text", self.home)]
        self.assertEqual(states, ["kept", "installed"])
        agent_skills.remove(COMMAND, self.home)
        self.assertEqual(own.read_text(), "mine")
        self.assertFalse((self.home / ".agents/skills/sbobinai").exists())
        self.assertTrue((self.home / ".agents/skills").is_dir())

    @unittest.skipIf(os.name == "nt", "links need a privilege on Windows")
    def test_a_linked_folder_is_not_followed(self):
        self.agents(".claude", "elsewhere")
        (self.home / ".claude/skills").mkdir()
        (self.home / ".claude/skills/sbobinai").symlink_to(self.home / "elsewhere")
        self.assertEqual(agent_skills.install(COMMAND, "x", self.home)[0]["state"], "kept")
        self.assertEqual(list((self.home / "elsewhere").iterdir()), [])

    def test_only_the_skill_of_this_installation_is_removed(self):
        self.agents(".claude")
        agent_skills.install(COMMAND, "text", self.home)
        self.assertEqual(agent_skills.remove('"/other/sbobinai"', self.home), [])
        self.assertEqual(len(agent_skills.installed(COMMAND, self.home)), 1)
        extra = self.home / ".claude/skills/sbobinai/notes.txt"
        extra.write_text("mine")
        self.assertEqual(len(agent_skills.remove(COMMAND, self.home)), 1)
        self.assertTrue(extra.is_file())

    def test_text_has_valid_front_matter_and_the_right_command(self):
        for text in (climan.skill_text(), climan.skill_text(COMMAND)):
            head = text.split("---\n")[1].splitlines()
            self.assertEqual([line.split(":")[0] for line in head], ["name", "description"])
            value = head[1].partition(": ")[2]
            self.assertNotIn(": ", value)  # would not be valid YAML
            self.assertNotIn(" #", value)
            self.assertLess(len(value), 1024)
            self.assertIn("leaves the computer", text)
        self.assertIn(COMMAND, climan.skill_text(COMMAND))
        self.assertIn("leave out `--config`", climan.skill_text(COMMAND))
        self.assertIn('--config "/a b/c.toml"', climan.skill_text(COMMAND, "/a b/c.toml"))

    def run_cli(self, *arguments):
        out = io.StringIO()
        with (
            patch.object(Path, "home", return_value=self.home),
            contextlib.redirect_stdout(out),
        ):
            code = cli.main(["skills", "--json", *arguments])
        return code, json.loads(out.getvalue())

    def test_command_lists_installs_and_removes(self):
        self.agents(".claude")
        with patch.dict(os.environ, {"SBOBINAI_COMMAND": "/Apps/Sbobin AI/sbobinai"}):
            self.assertEqual(self.run_cli()[1]["agents"][0]["state"], "missing")
            self.assertEqual(self.run_cli("--install")[1]["agents"][0]["state"], "installed")
            self.assertEqual(self.run_cli()[1]["agents"][0]["state"], "installed")
            self.assertEqual(self.run_cli("--remove")[1]["agents"][0]["state"], "removed")
            self.assertEqual(self.run_cli("--install", "--remove")[0], 2)
        with patch.dict(os.environ):
            os.environ.pop("SBOBINAI_COMMAND", None)
            self.run_cli("--install")
        text = (self.home / ".claude/skills/sbobinai/SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f'"{sys.executable}" -m audio_transcript', text)


class PackageCommandTests(Home):
    def test_typed_paths_refer_to_the_folder_of_the_user(self):
        here = os.path.abspath("talk.wav")
        self.assertEqual(
            packaged.absolute_files(["run", "--file", "talk.wav", "--file=talk.wav", "--json"]),
            ["run", "--file", here, f"--file={here}", "--json"],
        )

    def test_the_command_file_starts_the_private_program(self):
        python = Path("program/python/python.exe")
        program = setup.Program(self.home, (), Path("program"), python, "SbobinAI.exe")
        text = setup.write_command(program).read_text()
        self.assertIn("--cli", text)
        self.assertIn("%*" if os.name == "nt" else '"$@"', text)
        with patch.object(setup, "command_name", return_value="sbobinai.cmd"):
            self.assertIn("sbobinai.cmd", setup.skill_command(self.home))


class QuickStartTests(Home):
    def setUp(self):
        super().setUp()
        config = self.home / "config.toml"
        config.write_text(
            '[audio_transcript]\nbackend="mock"\nvad="none"\n'
            + "\n".join(
                f"{key}={json.dumps(str(self.home / key))}"
                for key in ("input_dir", "process_dir", "output_dir", "processed_dir")
            ),
            encoding="utf-8",
        )
        (self.home / "input_dir").mkdir()
        self.bridge = DesktopBridge(config)

    def test_needs_the_license_and_a_recording(self):
        with self.assertRaises(acceptance.LicenseNotAccepted):
            self.bridge.quick_start()
        acceptance.record(self.home)
        with self.assertRaisesRegex(ValueError, "Import a recording"):
            self.bridge.quick_start()

    def test_sends_every_recording_whole_and_keeps_the_originals(self):
        acceptance.record(self.home)
        for name in ("a.wav", "b.wav"):
            (self.home / "input_dir" / name).write_bytes(b"x")
        self.bridge.queue()
        with patch.object(self.bridge, "_work") as work:
            self.assertEqual(self.bridge.quick_start()["files"], ["a.wav", "b.wav"])
            self.bridge._worker.join()
        request = work.call_args.args[0]
        self.assertEqual([Path(p).name for p in request["sources"]], ["a.wav", "b.wav"])
        options = request["overrides"]
        self.assertEqual((options["start_seconds"], options["max_duration"]), (0, None))
        self.assertEqual((options["after_success"], options["language"]), ("keep-all", "auto"))

    def test_several_results_open_the_folder_that_holds_them_all(self):
        jobs = []
        for name in ("a", "b"):
            (self.home / "output_dir" / name / "v").mkdir(parents=True)
            jobs.append({"job_id": f"{name}/v", "status": "completed"})
        self.bridge._consume({"type": "job.started", "data": {"source": "a", "index": 1}})
        self.bridge._state["prepared"] = {"old": True}
        rev = self.bridge._live["rev"]
        self.bridge._consume(
            {"type": "job.started", "data": {"source": "b.wav", "index": 2, "total": 2}}
        )
        status = self.bridge.status()
        self.assertEqual(status["job"], {"source": "b.wav", "index": 2, "total": 2})
        self.assertNotIn("prepared", status)
        self.assertGreater(status["live"]["rev"], rev)
        self.bridge._consume({"type": "result", "ok": True, "jobs": jobs})
        self.assertEqual(self.bridge._result_folder, self.bridge._config.output_dir)
        self.assertFalse(self.bridge.status()["can_review"])

    def test_the_check_of_setup_speaks_the_language_of_the_worker(self):
        """Setup runs the same worker as the app: its request names the sources."""
        layout = Layout(self.home / "app")
        sample = self.home / "sample.wav"
        sample.write_bytes(b"x")
        with patch.object(services.subprocess, "run", side_effect=OSError("stop here")) as run:
            with self.assertRaisesRegex(OSError, "stop here"):
                services._sample(self.home / "config.toml", layout, sample, sys.executable)
        request = json.loads(run.call_args.kwargs["input"])
        self.assertEqual([Path(path).name for path in request["sources"]], ["sample.wav"])


if __name__ == "__main__":
    unittest.main()
