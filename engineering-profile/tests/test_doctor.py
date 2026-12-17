import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

DOCTOR_PATH = Path(__file__).resolve().parents[1] / "doctor.py"
SPEC = importlib.util.spec_from_file_location("engineering_profile_doctor", DOCTOR_PATH)
doctor = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(doctor)


class DoctorTests(unittest.TestCase):
    def test_detects_python_project_and_recommends_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pyproject.toml").write_text(
                '[tool.pytest.ini_options]\ntestpaths = ["tests"]\n',
                encoding="utf-8",
            )
            (root / "tests").mkdir()
            (root / "AGENTS.md").write_text("instructions", encoding="utf-8")
            (root / ".github/workflows").mkdir(parents=True)
            report = doctor.inspect_project(root)
            self.assertIn("Python", report["languages"])
            self.assertTrue(report["test_signals"]["tests_present"])
            self.assertIn("AGENTS.md", report["ai_instruction_files"])
            self.assertTrue(any(
                "pytest" in item for item in report["recommended_checks"]
            ))
            self.assertIn("Python", report["language_guidance"])
            self.assertTrue(any(
                "pip-audit" in item for item in report["security_recommendations"]
            ))
            rendered = doctor.render_report(report)
            self.assertIn("Language-specific standards:", rendered)
            self.assertIn("Security checks (not executed):", rendered)

    def test_detects_js_framework_and_test_script(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "package.json").write_text(json.dumps({
                "dependencies": {"react": "^18"},
                "scripts": {"test": "vitest run"},
            }), encoding="utf-8")
            (root / "package-lock.json").write_text("{}", encoding="utf-8")
            report = doctor.inspect_project(root)
            self.assertIn("JavaScript", report["languages"])
            self.assertIn("React", report["frameworks"])
            self.assertIn(
                "package.json:scripts.test",
                report["test_signals"]["configurations"],
            )

    def test_detects_kotlin_and_recommends_gradle_wrapper(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "build.gradle.kts").write_text("plugins {}", encoding="utf-8")
            (root / "gradlew").write_text("#!/bin/sh\\n", encoding="utf-8")
            report = doctor.inspect_project(root)
            self.assertIn("Kotlin", report["languages"])
            self.assertIn("./gradlew test", report["recommended_checks"])

    def test_flags_env_file_without_reading_its_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text("TOKEN=do-not-read", encoding="utf-8")
            report = doctor.inspect_project(root)
            finding = report["security_hygiene_findings"][0]
            self.assertEqual(finding["id"], "environment-files-present")
            self.assertNotIn("do-not-read", json.dumps(report))

    def test_flags_private_key_filename_without_reading_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "deploy-key.pem").write_text(
                "PRIVATE KEY MATERIAL", encoding="utf-8"
            )
            report = doctor.inspect_project(root)
            finding = next(
                item for item in report["security_hygiene_findings"]
                if item["id"] == "private-key-files-present"
            )
            self.assertIn("deploy-key.pem", finding["message"])
            self.assertNotIn("PRIVATE KEY MATERIAL", json.dumps(report))

    def test_rejects_missing_project_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing"
            with self.assertRaises(ValueError):
                doctor.inspect_project(missing)


if __name__ == "__main__":
    unittest.main()
