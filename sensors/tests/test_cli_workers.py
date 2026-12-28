"""Regression tests for the CLI's actual multi-worker subprocess entrypoint."""
import subprocess
from unittest.mock import patch
import sys
import tempfile
import unittest
from pathlib import Path

ENTRY = Path(__file__).resolve().parents[1] / "sensor_simulator.py"


class WorkerCLI(unittest.TestCase):
    def invoke(self, *args):
        with tempfile.TemporaryDirectory() as work:
            return subprocess.run(
                [sys.executable, str(ENTRY), *args],
                cwd=work, capture_output=True, text=True, timeout=20,
            )

    def test_default_dry_run_workers(self):
        result = self.invoke("--dry-run", "--once", "--devices", "4", "--workers", "2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stderr.count("Started 2 device(s)"), 2, result.stderr)

    def test_default_dry_run_single(self):
        result = self.invoke("--dry-run", "--once", "--devices", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Started 1 device(s)", result.stderr)

    def test_worker_failure_is_not_reported_as_success(self):
        sys.path.insert(0, str(ENTRY.parent))
        self.addCleanup(sys.path.remove, str(ENTRY.parent))
        from smarthome_sim import cli
        with tempfile.TemporaryDirectory() as work:
            config = Path(work) / "brokers.json"
            config.write_text('{"brokers":[{"host":"dry-run"}]}')
            args = [str(ENTRY), "--dry-run", "--once", "--devices", "2",
                    "--workers", "2", "--config", str(config)]
            with patch.object(sys, "argv", args), patch.object(cli.mp, "Process") as factory:
                failed = factory.return_value
                failed.is_alive.return_value = False
                failed.exitcode = 1
                with self.assertRaises(SystemExit) as caught:
                    cli.main()
                self.assertEqual(caught.exception.code, 1)

    def test_missing_explicit_config_fails(self):
        result = self.invoke("--dry-run", "--once", "--workers", "2", "--config", "missing.yml")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("Config error", result.stderr)


if __name__ == "__main__":
    unittest.main()
