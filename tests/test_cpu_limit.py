import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audio_transcript.adapters import devices


class CpuLimitTests(unittest.TestCase):
    def limit(self, quota, cpus=24):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(devices.sys, "platform", "linux"),
            patch.object(
                devices.os, "sched_getaffinity", lambda _pid: set(range(cpus)), create=True
            ),
        ):
            if quota is not None:
                (Path(folder) / "cpu.max").write_text(quota, encoding="ascii")
            return devices.cpu_limit(Path(folder))

    def test_container_quota_and_affinity_cap_the_count(self):
        self.assertEqual(self.limit("600000 100000\n"), 6)
        self.assertEqual(self.limit("50000 100000\n"), 1)
        self.assertEqual(self.limit("max 100000\n"), 24)
        self.assertEqual(self.limit(None, cpus=4), 4)
        self.assertEqual(self.limit("unreadable", cpus=4), 4)

    def test_other_systems_have_no_limit(self):
        with patch.object(devices.sys, "platform", "win32"):
            self.assertIsNone(devices.cpu_limit())

    def test_default_threads_respect_the_limit(self):
        with (
            patch.object(devices, "physical_cores", return_value=12),
            patch.object(devices, "cpu_limit", return_value=6),
        ):
            self.assertEqual(devices.default_cpu_threads(), 6)
        with (
            patch.object(devices, "physical_cores", return_value=12),
            patch.object(devices, "cpu_limit", return_value=None),
        ):
            self.assertEqual(devices.default_cpu_threads(), 12)


if __name__ == "__main__":
    unittest.main()
