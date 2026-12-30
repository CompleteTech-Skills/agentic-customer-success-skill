"""Standard-library tests for the use-case decision table and template index."""

from __future__ import annotations

import json
import pathlib
import re
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DECISION_TABLE_PATH = REPO_ROOT / "references" / "use-case-decision-table.md"
TEMPLATE_INDEX_PATH = REPO_ROOT / "references" / "template-index.json"

BACKTICK_ID_RE = re.compile(r"`([a-z0-9-]+)`")


def load_template_ids(index_path: pathlib.Path = TEMPLATE_INDEX_PATH) -> set[str]:
    """Return the set of template IDs declared in template-index.json."""
    data = json.loads(index_path.read_text(encoding="utf-8"))
    templates = data.get("templates")
    if not isinstance(templates, list) or not templates:
        raise AssertionError("template-index.json must contain a non-empty 'templates' list")
    ids: set[str] = set()
    for entry in templates:
        template_id = entry.get("id")
        if not isinstance(template_id, str) or not template_id.strip():
            raise AssertionError(f"Invalid template entry: {entry!r}")
        if template_id in ids:
            raise AssertionError(f"Duplicate template ID in index: {template_id}")
        ids.add(template_id)
    return ids


def parse_decision_table(markdown_text: str) -> list[dict[str, object]]:
    """Parse scenario rows from the Markdown use-case decision table."""
    rows: list[dict[str, object]] = []
    in_table = False
    for raw_line in markdown_text.splitlines():
        line = raw_line.strip()
        if not line.startswith("|"):
            if in_table:
                break
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) != 3:
            continue
        if cells[0].lower() == "scenario":
            in_table = True
            continue
        if all(set(cell) <= {"-", ":", " "} for cell in cells):
            continue
        if not in_table:
            continue
        primary_ids = BACKTICK_ID_RE.findall(cells[1])
        supporting_ids = BACKTICK_ID_RE.findall(cells[2])
        rows.append(
            {
                "scenario": cells[0],
                "primary_raw": cells[1],
                "supporting_raw": cells[2],
                "primary_ids": primary_ids,
                "supporting_ids": supporting_ids,
            }
        )
    return rows


def validate_decision_rows(rows: list[dict[str, object]], valid_ids: set[str]) -> list[str]:
    """Validate parsed decision-table rows against the indexed template IDs.

    Returns a list of error messages (empty when valid).
    """
    errors: list[str] = []
    if not rows:
        return ["Decision table has no scenario rows"]

    seen_primary: set[str] = set()
    for row in rows:
        scenario = str(row["scenario"])
        primary_ids = list(row["primary_ids"])  # type: ignore[arg-type]
        supporting_ids = list(row["supporting_ids"])  # type: ignore[arg-type]

        if len(primary_ids) != 1:
            errors.append(f"Row {scenario!r} must declare exactly one primary template ID")
            continue

        primary = primary_ids[0]
        if primary not in valid_ids:
            errors.append(f"Unknown primary template ID {primary!r} in row {scenario!r}")
        else:
            seen_primary.add(primary)

        for support in supporting_ids:
            if support not in valid_ids:
                errors.append(f"Unknown supporting template ID {support!r} in row {scenario!r}")
            if support == primary:
                errors.append(f"Row {scenario!r} repeats primary template ID {primary!r} as supporting")

    missing = sorted(valid_ids - seen_primary)
    if missing:
        errors.append(f"Indexed templates missing as primary choices: {', '.join(missing)}")

    return errors


class ArtifactSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.template_ids = load_template_ids()
        cls.table_text = DECISION_TABLE_PATH.read_text(encoding="utf-8")
        cls.rows = parse_decision_table(cls.table_text)

    def test_all_primary_and_supporting_ids_are_valid_and_indexed_templates_are_reachable(self) -> None:
        errors = validate_decision_rows(self.rows, self.template_ids)
        self.assertEqual(errors, [], "\n".join(errors))

    def test_validator_rejects_unknown_primary_id(self) -> None:
        synthetic = list(self.rows) + [
            {
                "scenario": "Unknown primary scenario",
                "primary_raw": "`nonexistent-primary`",
                "supporting_raw": "`meeting-notes`",
                "primary_ids": ["nonexistent-primary"],
                "supporting_ids": ["meeting-notes"],
            }
        ]
        errors = validate_decision_rows(synthetic, self.template_ids)
        self.assertTrue(any("nonexistent-primary" in err for err in errors), errors)

    def test_validator_rejects_unknown_supporting_id(self) -> None:
        synthetic = list(self.rows) + [
            {
                "scenario": "Unknown supporting scenario",
                "primary_raw": "`meeting-notes`",
                "supporting_raw": "`nonexistent-support`",
                "primary_ids": ["meeting-notes"],
                "supporting_ids": ["nonexistent-support"],
            }
        ]
        errors = validate_decision_rows(synthetic, self.template_ids)
        self.assertTrue(any("nonexistent-support" in err for err in errors), errors)

    def test_validator_rejects_unreachable_indexed_template(self) -> None:
        filtered = [row for row in self.rows if row["primary_ids"] != ["client-health-scorecard"]]
        errors = validate_decision_rows(filtered, self.template_ids)
        self.assertTrue(any("client-health-scorecard" in err for err in errors), errors)

    def test_new_scenarios_map_to_expected_primary_artifacts(self) -> None:
        by_primary: dict[str, list[str]] = {}
        for row in self.rows:
            for template_id in row["primary_ids"]:  # type: ignore[union-attr]
                by_primary.setdefault(template_id, []).append(str(row["scenario"]).lower())

        expected_keywords = {
            "client-health-scorecard": ("health",),
            "quarterly-business-review": ("quarterly", "review"),
            "client-satisfaction-survey": ("satisfaction", "survey"),
            "communication-cadence-plan": ("cadence",),
            "success-criteria-review": ("success criteria",),
        }
        for template_id, keywords in expected_keywords.items():
            self.assertIn(template_id, by_primary, f"Missing primary row for {template_id}")
            scenarios = by_primary[template_id]
            self.assertTrue(
                any(all(keyword in scenario for keyword in keywords) for scenario in scenarios),
                f"No scenario for {template_id} matched keywords {keywords}; got {scenarios}",
            )

    def test_key_scenario_distinctions_are_preserved(self) -> None:
        primary_to_scenarios: dict[str, list[str]] = {}
        for row in self.rows:
            scenario = str(row["scenario"]).lower()
            for template_id in row["primary_ids"]:  # type: ignore[union-attr]
                primary_to_scenarios.setdefault(template_id, []).append(scenario)

        # Executive check-ins stay distinct from scheduled quarterly business reviews.
        self.assertIn("executive-check-in-brief", primary_to_scenarios)
        self.assertIn("quarterly-business-review", primary_to_scenarios)
        self.assertTrue(
            set(primary_to_scenarios["executive-check-in-brief"]).isdisjoint(
                primary_to_scenarios["quarterly-business-review"]
            ),
            "Executive check-in and quarterly business review must be distinct scenarios",
        )

        # Gathering feedback stays distinct from seeking permission for advocacy.
        self.assertIn("client-satisfaction-survey", primary_to_scenarios)
        self.assertIn("testimonial-referral-request-plan", primary_to_scenarios)
        self.assertTrue(
            set(primary_to_scenarios["client-satisfaction-survey"]).isdisjoint(
                primary_to_scenarios["testimonial-referral-request-plan"]
            ),
            "Satisfaction survey and testimonial/referral request must be distinct scenarios",
        )

    def test_guidance_preserves_routing_evidence_and_approval_gates(self) -> None:
        lower_text = self.table_text.lower()
        self.assertIn("routing", lower_text)
        self.assertIn("evidence", lower_text)
        self.assertIn("human review", lower_text)
        self.assertIn("client approval", lower_text)


if __name__ == "__main__":
    unittest.main()
