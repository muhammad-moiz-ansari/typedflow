import unittest

from typedflow.executor import WorkflowExecutor
from typedflow.model import Workflow
from typedflow.tools import default_registry


class WorkflowExecutorTests(unittest.TestCase):
    def test_end_to_end_execution(self):
        workflow = Workflow.from_dict(
            {
                "id": "report",
                "nodes": [
                    {"id": "s", "tool": "search_catalog", "args": {"category": "laptop", "max_price": 200000}},
                    {"id": "r", "tool": "summarize", "args": {"items": "$s.items", "limit": 1}, "depends_on": ["s"]},
                ],
                "output_node": "r",
            }
        )
        result = WorkflowExecutor(default_registry()).execute(workflow)
        self.assertTrue(result.success)
        self.assertIn("Atlas 14", result.output["summary"])

    def test_fallback_repairs_runtime_failure(self):
        workflow = Workflow.from_dict(
            {
                "id": "repair",
                "nodes": [
                    {"id": "x", "tool": "always_fail", "args": {"query": "Atlas 14"}, "fallback_tool": "fallback_reviews"}
                ],
                "output_node": "x",
            }
        )
        static = WorkflowExecutor(default_registry(), enable_repair=False).execute(workflow)
        repaired = WorkflowExecutor(default_registry(), enable_repair=True).execute(workflow)
        self.assertFalse(static.success)
        self.assertTrue(repaired.success)
        self.assertEqual(1, repaired.recovered_failures)


if __name__ == "__main__":
    unittest.main()
