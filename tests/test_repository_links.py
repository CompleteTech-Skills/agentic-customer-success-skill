"""Offline checks for the skill's canonical repository links."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "CompleteTech-Skills/agentic-customer-success-skill"
HOMEPAGE = f"https://github.com/{REPOSITORY}"

SPEC = importlib.util.spec_from_file_location("quality", ROOT / "scripts/validate_quality.py")
assert SPEC and SPEC.loader
quality = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(quality)


class RepositoryLinkTests(unittest.TestCase):
    def test_canonical_checkout_references(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        manifest = json.loads((ROOT / "skill-package.json").read_text(encoding="utf-8"))
        onboarding = (ROOT / "ONBOARDING.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")

        self.assertIn(f"homepage: {HOMEPAGE}", skill)
        self.assertEqual(manifest["repository"], REPOSITORY)
        self.assertIn(f"git clone {HOMEPAGE}.git agentic-customer-success-skill", onboarding)
        self.assertIn("cd agentic-customer-success-skill", onboarding)
        self.assertIn("https://github.com/CompleteTech-Skills/agentic-services-orchestrator-skill/blob/main/references/skill-family.md", onboarding)
        self.assertIn(f"Homepage: {HOMEPAGE}", readme)

    def test_canonical_and_legacy_homepages_are_accepted(self):
        self.assertTrue(quality.valid_skill_homepage(HOMEPAGE))
        self.assertTrue(quality.valid_skill_homepage("https://github.com/CompleteTech-LLC/agentic-customer-success-skill"))

    def test_invalid_homepages_are_rejected(self):
        for homepage in (
            "https://github.com/CompleteTech-Skills/another-skill",
            "https://github.com/CompleteTech-LLC/another-skill",
            "https://github.com/Unrelated/agentic-customer-success-skill",
            "https://github.com/CompleteTech-Skills/agentic-customer-success-skill.evil",
            "https://github.com.evil/CompleteTech-Skills/agentic-customer-success-skill",
            "http://github.com/CompleteTech-Skills/agentic-customer-success-skill",
            "https://github.com/CompleteTech-Skills/agentic-customer-success-skill/extra",
            "https://github.com/CompleteTech-Skills/agentic-customer-success-skill?redirect=evil",
            "",
            None,
        ):
            with self.subTest(homepage=homepage):
                self.assertFalse(quality.valid_skill_homepage(homepage))


if __name__ == "__main__":
    unittest.main()
