import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROFILE = Path(__file__).resolve().parents[1]
INSTALLER = PROFILE / "install.py"


class InstallerTests(unittest.TestCase):
    def test_dry_run_does_not_create_files(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, str(INSTALLER), directory, "--dry-run"],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Would install 7 file(s)", result.stdout)
            self.assertFalse((Path(directory) / "AGENTS.md").exists())

    def test_install_preserves_existing_instructions_and_copies_doctor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "AGENTS.md").write_text("my project rules", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(INSTALLER), directory],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                (root / "AGENTS.md").read_text(encoding="utf-8"),
                "my project rules",
            )
            self.assertTrue((root / ".engineering-profile/doctor.py").is_file())
            self.assertTrue((root / ".github/copilot-instructions.md").is_file())

    def test_refuses_symlinked_destination_parent(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            try:
                (root / ".github").symlink_to(Path(outside), target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("directory symlinks are unavailable on this platform")
            result = subprocess.run(
                [sys.executable, str(INSTALLER), directory],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("Refusing to write through symlink", result.stderr)
            self.assertEqual(list(Path(outside).iterdir()), [])

    def test_force_replaces_existing_instructions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "AGENTS.md").write_text("old", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(INSTALLER), directory, "--force"],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(
                "Software Engineering Standards",
                (root / "AGENTS.md").read_text(encoding="utf-8"),
            )


if __name__ == "__main__":
    unittest.main()
