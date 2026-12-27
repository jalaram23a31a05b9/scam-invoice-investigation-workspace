"""Checks for proposed contracts, not tests of an invoice analysis service."""

import json
from pathlib import Path
import unittest
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "contracts" / name).read_text(encoding="utf-8"))


POLICY = read("risk-policy.json")
RULES = {r["id"]: r for r in POLICY["rules"]}
MODEL = Draft202012Validator(read("assessment.schema.json"))


def proposed_outcome(scenario):
    """Review the arithmetic of proposed examples given preselected flags."""
    if not scenario["readable"]:
        return None, None
    groups = {}
    for key in scenario["rules"]:
        rule = RULES[key]
        group = rule["group"]
        groups[group] = max(groups.get(group, 0), rule["points"])
    score = min(100, sum(groups.values()))
    (label,) = [b["label"] for b in POLICY["bands"] if b["min"] <= score <= b["max"]]
    return score, label


class DesignTests(unittest.TestCase):
    def test_complete_bands(self):
        self.assertEqual(
            [b["label"] for b in POLICY["bands"]], ["Low", "Medium", "High", "Critical"]
        )
        values = [v for b in POLICY["bands"] for v in range(b["min"], b["max"] + 1)]
        self.assertEqual(values, list(range(101)))

    def test_unique_indicators_with_actions(self):
        self.assertEqual(len(RULES), len(POLICY["rules"]))
        for rule in RULES.values():
            self.assertTrue(
                all(rule[key].strip() for key in ("group", "condition", "action"))
            )
            self.assertTrue(type(rule["points"]) is int and 0 < rule["points"] <= 100)

    def test_scenarios(self):
        examples = read("scenarios.json")
        self.assertEqual(
            {s["label"] for s in examples}, {None, "Low", "Medium", "High", "Critical"}
        )
        for example in examples:
            with self.subTest(example["name"]):
                self.assertEqual(
                    proposed_outcome(example), (example["score"], example["label"])
                )

    def test_model_schema(self):
        MODEL.check_schema(MODEL.schema)
        MODEL.validate(
            {
                "status": "supported",
                "claims": [
                    {"observation": "Both pages show 4826.", "source_ids": ["S1", "S2"]}
                ],
                "suggestions": ["compare_records"],
            }
        )
        MODEL.validate(
            {"status": "insufficient_evidence", "claims": [], "suggestions": []}
        )

    def test_invalid_claims(self):
        for ids in ([], ["https://example.invalid"], ["S1", "S1"], ["S0"]):
            with self.subTest(ids), self.assertRaises(ValidationError):
                MODEL.validate(
                    {
                        "status": "supported",
                        "claims": [
                            {"observation": "Review this total.", "source_ids": ids}
                        ],
                        "suggestions": [],
                    }
                )

    def test_abstention_cannot_introduce_evidence(self):
        with self.assertRaises(ValidationError):
            MODEL.validate(
                {
                    "status": "insufficient_evidence",
                    "claims": [{"observation": "Example.", "source_ids": ["S1"]}],
                    "suggestions": [],
                }
            )

    def test_model_cannot_supply_decision_fields(self):
        for key in ("score", "verified", "verdict", "workspace_id", "payment_url"):
            with self.subTest(key), self.assertRaises(ValidationError):
                MODEL.validate(
                    {
                        "status": "insufficient_evidence",
                        "claims": [],
                        "suggestions": [],
                        key: 1,
                    }
                )

    def test_supported_answer_requires_claims(self):
        with self.assertRaises(ValidationError):
            MODEL.validate({"status": "supported", "claims": [], "suggestions": []})


if __name__ == "__main__":
    unittest.main()
