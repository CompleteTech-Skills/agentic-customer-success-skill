from __future__ import annotations

import configparser
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = ROOT / "scripts" / "validate_quality.py"


def load_validator():
    spec = importlib.util.spec_from_file_location("validate_quality_under_test", VALIDATOR_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validate_quality = load_validator()


MINIMAL_SKILL_MD = """---
name: sample-skill
description: Sample skill for unit tests
version: 1.0.0
metadata:
  openclaw:
    skillKey: sample-skill
    homepage: https://github.com/CompleteTech-Skills/agentic-customer-success-skill
    requires:
      bins:
        - python3
---

# Sample Skill
"""


def write_text(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


class TestQualityExclusions(unittest.TestCase):
    def test_private_inputs_at_root_and_below_are_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            private_files = [
                ".env",
                "sub/.env",
                ".env.local",
                "sub/.env.production",
                "secrets.json",
                "sub/secrets.json",
                "app_secret.ini",
                "sub/app_secret.ini",
                "app_local.ini",
                "sub/app_local.ini",
            ]
            for rel in private_files:
                write_text(temp_root / rel, "{invalid json\n[unclosed\n")

            ordinary_files = {
                "example.json": json.dumps({"ok": True}),
                "example.ini": "[section]\nkey = value\n",
                "scripts/validate_quality.py": "VALUE = 1\n",
                "scripts/helper.py": "VALUE = 2\n",
            }
            for rel, content in ordinary_files.items():
                write_text(temp_root / rel, content)

            with mock.patch.object(validate_quality, "ROOT", temp_root):
                found = [p.relative_to(temp_root).as_posix() for p in validate_quality.iter_files(".json", ".ini", ".py")]
                self.assertEqual(found, sorted(ordinary_files))
                validate_quality.parse_structured_files()

    def test_ordinary_malformed_json_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            write_text(temp_root / "example.json", "{not valid json")
            with mock.patch.object(validate_quality, "ROOT", temp_root):
                with self.assertRaises(json.JSONDecodeError):
                    validate_quality.parse_structured_files()

    def test_ordinary_malformed_ini_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            write_text(temp_root / "example.ini", "missing section header\nkey = value\n")
            with mock.patch.object(validate_quality, "ROOT", temp_root):
                with self.assertRaises(configparser.MissingSectionHeaderError):
                    validate_quality.parse_structured_files()

    def test_bundle_ignore_does_not_suppress_non_private_checkout_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            write_text(temp_root / "preview" / "bad.json", "{not valid json")
            with mock.patch.object(validate_quality, "ROOT", temp_root):
                found = [p.relative_to(temp_root).as_posix() for p in validate_quality.iter_files(".json")]
                self.assertEqual(found, ["preview/bad.json"])
                with self.assertRaises(json.JSONDecodeError):
                    validate_quality.parse_structured_files()

    def test_missing_required_patterns_fail_validation(self) -> None:
        required = list(validate_quality.REQUIRED_CLAWHUBIGNORE_PATTERNS)
        for missing in required:
            with self.subTest(missing=missing):
                with tempfile.TemporaryDirectory() as tmp:
                    temp_root = Path(tmp)
                    write_text(temp_root / "SKILL.md", MINIMAL_SKILL_MD)
                    write_text(temp_root / "CLAW_HUB_PUBLISHING.md", "# Publishing\n")
                    remaining = [pat for pat in required if pat != missing]
                    write_text(temp_root / ".clawhubignore", "\n".join(remaining) + "\n")
                    with mock.patch.object(validate_quality, "ROOT", temp_root):
                        with self.assertRaisesRegex(RuntimeError, r"missing required pattern"):
                            validate_quality.validate_clawhub_bundle()

    def test_default_fallback_patterns_stay_consistent(self) -> None:
        defaults = validate_quality.DEFAULT_CLAWHUBIGNORE_PATTERNS
        for required in validate_quality.REQUIRED_CLAWHUBIGNORE_PATTERNS:
            self.assertIn(required, defaults)
        self.assertIn("scripts/validate_quality.py", defaults)

        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            with mock.patch.object(validate_quality, "ROOT", temp_root):
                patterns = validate_quality.ignore_patterns()
            self.assertEqual(patterns, defaults)

    def test_binary_logo_stays_outside_publish_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            write_text(temp_root / "SKILL.md", MINIMAL_SKILL_MD)
            write_text(temp_root / "CLAW_HUB_PUBLISHING.md", "# Publishing\n")
            write_text(
                temp_root / ".clawhubignore",
                "\n".join(validate_quality.DEFAULT_CLAWHUBIGNORE_PATTERNS) + "\n",
            )
            logo = temp_root / "assets" / "logo.png"
            logo.parent.mkdir(parents=True, exist_ok=True)
            logo.write_bytes(b"\x89PNG\r\n\x1a\n")

            with mock.patch.object(validate_quality, "ROOT", temp_root):
                patterns = validate_quality.ignore_patterns()
                candidates = [p.relative_to(temp_root).as_posix() for p in validate_quality.publish_candidate_files(patterns)]
                self.assertNotIn("assets/logo.png", candidates)
                self.assertIn("SKILL.md", candidates)
                validate_quality.validate_clawhub_bundle()


if __name__ == "__main__":
    unittest.main()
