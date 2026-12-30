"""Standard-library tests for the local draft workflow in scripts/render_customer_success.py."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SUBSET_FILES = (
    Path("scripts") / "render_customer_success.py",
    Path("scripts") / "render_pdf.py",
    Path("references") / "customer-success-catalog.md",
    Path("references") / "template-index.json",
)
PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
CATALOG_HEADING_RE = re.compile(r"^### ([^\s]+)\s*$", re.MULTILINE)
EXPECTED_TEMPLATE_COUNT = 20

# Runs the renderer script in an isolated Python process with reportlab blocked
# from import so the documented Markdown-only fallback is exercised deterministically
# whether or not reportlab is installed in the test environment.
BLOCK_REPORTLAB_RUNNER = r"""
import importlib.abc
import runpy
import sys

class BlockReportlab(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname == "reportlab" or fullname.startswith("reportlab."):
            raise ImportError("No module named 'reportlab'")
        return None

sys.meta_path.insert(0, BlockReportlab())
script = sys.argv[1]
sys.argv = [script, *sys.argv[2:]]
runpy.run_path(script, run_name="__main__")
"""


def _copy_checkout_subset(destination: Path) -> Path:
    for rel_path in SUBSET_FILES:
        src = REPO_ROOT / rel_path
        dst = destination / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return destination


def _tree_snapshot(root: Path) -> set[str]:
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if "__pycache__" not in path.parts
    }


def _load_index(root: Path) -> list[dict[str, str]]:
    data = json.loads((root / "references" / "template-index.json").read_text(encoding="utf-8"))
    return data["templates"]


def _extract_catalog_sections(root: Path) -> tuple[list[str], dict[str, str]]:
    text = (root / "references" / "customer-success-catalog.md").read_text(encoding="utf-8")
    matches = list(CATALOG_HEADING_RE.finditer(text))
    ids: list[str] = []
    bodies: dict[str, str] = {}
    for idx, match in enumerate(matches):
        template_id = match.group(1)
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        ids.append(template_id)
        bodies[template_id] = text[start:end].strip()
    return ids, bodies


class CustomerSuccessCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory(prefix="cs-cli-test-")
        self.addCleanup(self._tmpdir.cleanup)
        self.checkout = _copy_checkout_subset(Path(self._tmpdir.name) / "checkout")
        self.script = self.checkout / "scripts" / "render_customer_success.py"
        self.index = _load_index(self.checkout)
        self.catalog_ids, self.catalog_bodies = _extract_catalog_sections(self.checkout)

    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(self.script), *args],
            cwd=str(self.checkout),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def _run_cli_without_reportlab(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-c", BLOCK_REPORTLAB_RUNNER, str(self.script), *args],
            cwd=str(self.checkout),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def _assert_no_new_artifacts(self, before: set[str]) -> None:
        after = _tree_snapshot(self.checkout)
        self.assertEqual(after, before, f"Unexpected filesystem changes: {sorted(after ^ before)}")
        self.assertFalse((self.checkout / "output").exists())
        self.assertEqual(list(self.checkout.rglob("*.pdf")), [])
        self.assertEqual(list(self.checkout.rglob("*.png")), [])

    def test_index_catalog_and_list_output_match(self) -> None:
        index_ids = [item["id"] for item in self.index]
        self.assertEqual(len(self.index), EXPECTED_TEMPLATE_COUNT)
        self.assertEqual(len(set(index_ids)), EXPECTED_TEMPLATE_COUNT)
        for item in self.index:
            self.assertTrue(item["id"].strip())
            self.assertTrue(item["stage"].strip())
            self.assertTrue(item["type"].strip())

        self.assertEqual(self.catalog_ids, index_ids)

        before = _tree_snapshot(self.checkout)
        result = self._run_cli("--list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        expected_lines = [f"{item['id']}\t{item['stage']}\t{item['type']}" for item in self.index]
        self.assertEqual(result.stdout.splitlines(), expected_lines)
        self._assert_no_new_artifacts(before)

    def test_stage_and_type_filters_separately_and_together(self) -> None:
        before = _tree_snapshot(self.checkout)

        stage_cases = ["relationship", "routing", "risk", "no-such-stage"]
        for stage in stage_cases:
            with self.subTest(stage=stage):
                result = self._run_cli("--list", "--stage", stage)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                expected = [
                    f"{item['id']}\t{item['stage']}\t{item['type']}"
                    for item in self.index
                    if item["stage"] == stage
                ]
                self.assertEqual(result.stdout.splitlines(), expected)

        type_cases = ["review", "plan", "notes", "no-such-type"]
        for artifact_type in type_cases:
            with self.subTest(artifact_type=artifact_type):
                result = self._run_cli("--list", "--type", artifact_type)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                expected = [
                    f"{item['id']}\t{item['stage']}\t{item['type']}"
                    for item in self.index
                    if item["type"] == artifact_type
                ]
                self.assertEqual(result.stdout.splitlines(), expected)

        combined_cases = [
            ("risk", "plan"),
            ("relationship", "plan"),
            ("executive", "review"),
            ("onboarding", "review"),
        ]
        for stage, artifact_type in combined_cases:
            with self.subTest(stage=stage, artifact_type=artifact_type):
                result = self._run_cli("--list", "--stage", stage, "--type", artifact_type)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                expected = [
                    f"{item['id']}\t{item['stage']}\t{item['type']}"
                    for item in self.index
                    if item["stage"] == stage and item["type"] == artifact_type
                ]
                self.assertEqual(result.stdout.splitlines(), expected)

        self._assert_no_new_artifacts(before)

    def test_every_template_renders_with_boundaries_and_placeholder_handling(self) -> None:
        all_ids = [item["id"] for item in self.index]
        synthetic_pool = [
            "Northwind Trading Co. (pilot)",
            "Renée Müller — support triage",
            "mode=strict&tier=enterprise",
            "2026-06-15",
            "Ops Lead — 東京",
        ]

        for template_id in all_ids:
            with self.subTest(template_id=template_id):
                before = _tree_snapshot(self.checkout)
                expected_body = self.catalog_bodies[template_id]

                # Render with no variables: output stays within template boundaries
                # and retains all catalog placeholders.
                raw_result = self._run_cli("--template", template_id, "--no-pdf")
                self.assertEqual(raw_result.returncode, 0, raw_result.stderr)
                self.assertEqual(raw_result.stderr, "")
                rendered_raw = raw_result.stdout.strip()
                self.assertEqual(rendered_raw, expected_body)
                self.assertTrue(rendered_raw.startswith("# "))
                self.assertNotIn("\n### ", rendered_raw)
                for other_id in all_ids:
                    if other_id != template_id:
                        self.assertNotIn(f"### {other_id}", rendered_raw)

                placeholders = sorted(set(PLACEHOLDER_RE.findall(expected_body)))
                self.assertTrue(placeholders, f"Expected placeholders in {template_id}")

                # Render with synthetic values (spaces, Unicode, embedded equals) for every placeholder.
                assigned: dict[str, str] = {}
                var_args: list[str] = []
                for idx, name in enumerate(placeholders):
                    value = synthetic_pool[idx % len(synthetic_pool)]
                    if idx == 0:
                        value = f"{value} [{name}=ok]"
                    assigned[name] = value
                    var_args.extend(["--var", f"{name}={value}"])

                filled_result = self._run_cli("--template", template_id, "--no-pdf", *var_args)
                self.assertEqual(filled_result.returncode, 0, filled_result.stderr)
                self.assertEqual(filled_result.stderr, "")
                rendered_filled = filled_result.stdout.strip()
                self.assertNotIn("\n### ", rendered_filled)
                for value in assigned.values():
                    self.assertIn(value, rendered_filled)
                self.assertEqual(PLACEHOLDER_RE.findall(rendered_filled), [])
                self._assert_no_new_artifacts(before)

    def test_readme_account_profile_example_partial_substitution(self) -> None:
        before = _tree_snapshot(self.checkout)
        result = self._run_cli(
            "--template",
            "client-account-profile",
            "--var",
            "client_name=Acme",
            "--var",
            "workflow=support triage agent",
            "--no-pdf",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertIn("Client: Acme", result.stdout)
        self.assertIn("Workflow: support triage agent", result.stdout)
        self.assertIn("Prepared by: {prepared_by}", result.stdout)
        self.assertIn("Date: {date}", result.stdout)
        self._assert_no_new_artifacts(before)

    def test_synthetic_spaces_unicode_and_embedded_equals_values(self) -> None:
        before = _tree_snapshot(self.checkout)
        client_value = "Café Northwind — 東京"
        workflow_value = "triage route=alpha=beta"
        prepared_by_value = "Renée Müller (ops)"
        date_value = "2026-06-30"

        result = self._run_cli(
            "--template",
            "client-account-profile",
            "--no-pdf",
            "--var",
            f"client_name={client_value}",
            "--var",
            f"workflow={workflow_value}",
            "--var",
            f"prepared_by={prepared_by_value}",
            "--var",
            f"date={date_value}",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertIn(f"Client: {client_value}", result.stdout)
        self.assertIn(f"Workflow: {workflow_value}", result.stdout)
        self.assertIn(f"Prepared by: {prepared_by_value}", result.stdout)
        self.assertIn(f"Date: {date_value}", result.stdout)
        self.assertEqual(PLACEHOLDER_RE.findall(result.stdout), [])
        self._assert_no_new_artifacts(before)

    def test_invalid_inputs_fail_without_creating_artifacts(self) -> None:
        cases = [
            ("missing_template_and_list", (), "provide --list or --template"),
            ("unknown_template", ("--template", "does-not-exist"), "Unknown template: does-not-exist"),
            (
                "malformed_var_missing_equals",
                ("--template", "client-account-profile", "--no-pdf", "--var", "client_name"),
                "--var must be key=value",
            ),
            (
                "malformed_var_empty_key",
                ("--template", "client-account-profile", "--no-pdf", "--var", "=Acme"),
                "--var key cannot be empty",
            ),
            (
                "malformed_var_whitespace_key",
                ("--template", "client-account-profile", "--no-pdf", "--var", "   =Acme"),
                "--var key cannot be empty",
            ),
        ]
        for label, args, expected_stderr in cases:
            with self.subTest(case=label):
                before = _tree_snapshot(self.checkout)
                result = self._run_cli(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected_stderr, result.stderr)
                self._assert_no_new_artifacts(before)

    def test_markdown_fallback_when_reportlab_unavailable(self) -> None:
        before = _tree_snapshot(self.checkout)
        out_pdf = self.checkout / "custom" / "draft.pdf"
        out_png = self.checkout / "custom" / "draft.png"
        result = self._run_cli_without_reportlab(
            "--template",
            "client-account-profile",
            "--out",
            str(out_pdf),
            "--png",
            str(out_png),
            "--var",
            "client_name=Acme",
            "--var",
            "workflow=support triage agent",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Client: Acme", result.stdout)
        self.assertIn("Workflow: support triage agent", result.stdout)
        self.assertIn("Prepared by: {prepared_by}", result.stdout)
        self.assertIn("[skip PDF]", result.stderr)
        self.assertIn("pip install -r requirements.txt", result.stderr)
        self.assertFalse(out_pdf.exists())
        self.assertFalse(out_png.exists())
        self._assert_no_new_artifacts(before)


if __name__ == "__main__":
    unittest.main()
