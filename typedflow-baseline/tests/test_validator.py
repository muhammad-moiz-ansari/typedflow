import unittest

from typedflow.model import Workflow
from typedflow.tools import default_registry
from typedflow.validator import WorkflowValidator


class WorkflowValidatorTests(unittest.TestCase):
    def setUp(self):
        self.validator = WorkflowValidator(default_registry())

    def test_accepts_valid_workflow(self):
        workflow = Workflow.from_dict(
            {
                "id": "ok",
                "objective": "test",
                "nodes": [
                    {"id": "s", "tool": "search_catalog", "args": {"category": "laptop", "max_price": 200000}},
                    {"id": "r", "tool": "summarize", "args": {"items": "$s.items"}, "depends_on": ["s"]},
                ],
                "output_node": "r",
            }
        )
        self.assertEqual([], self.validator.validate(workflow))

    def test_rejects_cycle_and_bad_reference(self):
        workflow = Workflow.from_dict(
            {
                "id": "bad",
                "nodes": [
                    {"id": "a", "tool": "fallback_reviews", "args": {"query": "$missing.value"}, "depends_on": ["b"]},
                    {"id": "b", "tool": "fallback_reviews", "args": {"query": "x"}, "depends_on": ["a"]},
                ],
                "output_node": "b",
            }
        )
        codes = {issue.code for issue in self.validator.validate(workflow)}
        self.assertIn("cycle", codes)
        self.assertIn("invalid_reference", codes)


if __name__ == "__main__":
    unittest.main()
