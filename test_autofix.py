import unittest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.models import ReviewResult, PRSummary, InlineComment, PRRating, PRFinding
from app.autofix import autofix_pull_request


class TestAutoFix(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("app.main.autofix_pull_request")
    def test_api_autofix_endpoint(self, mock_autofix):
        mock_autofix.return_value = {
            "status": "success",
            "pr_number": 1,
            "fix_branch": "ai-fixes/pr-1",
            "companion_pr_number": 2,
            "companion_pr_url": "https://github.com/test-owner/test-repo/pull/2",
            "fixed_files": ["main.py"],
            "message": "Auto-fix companion PR created successfully!"
        }

        response = self.client.post(
            "/api/autofix",
            json={"owner": "test-owner", "repo": "test-repo", "pr_number": 1}
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["fix_branch"], "ai-fixes/pr-1")
        self.assertEqual(data["companion_pr_number"], 2)

    def test_webhook_autofix_comment_trigger(self):
        payload = {
            "action": "created",
            "issue": {"number": 10, "pull_request": {"url": "https://..."}},
            "comment": {"body": "@ai-review fix please resolve issues"},
            "repository": {
                "name": "test-repo",
                "owner": {"login": "test-owner"}
            }
        }
        response = self.client.post(
            "/webhook",
            headers={"X-GitHub-Event": "issue_comment"},
            json=payload
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("status"), "queued")
        self.assertEqual(data.get("action"), "autofix")
        self.assertEqual(data.get("pr_number"), 10)

    @patch("app.autofix.get_pull_request")
    @patch("app.autofix.review_code")
    @patch("app.autofix.create_or_update_branch")
    @patch("app.autofix.get_file_contents")
    @patch("app.autofix.generate_file_fix")
    @patch("app.autofix.commit_file_change")
    @patch("app.autofix.create_companion_pull_request")
    @patch("app.autofix.post_review_comment")
    def test_autofix_pull_request_orchestration(
        self,
        mock_post_comment,
        mock_create_pr,
        mock_commit_change,
        mock_generate_fix,
        mock_get_contents,
        mock_create_branch,
        mock_review_code,
        mock_get_pr
    ):
        # Mock Pull Request
        mock_pr = MagicMock()
        mock_pr.head.sha = "abcdef123456"
        mock_pr.head.ref = "feature/calc"
        mock_pr.base.ref = "main"

        mock_file = MagicMock()
        mock_file.filename = "calc.py"
        mock_file.patch = "@@ -1,3 +1,3 @@"
        mock_file.status = "modified"
        mock_pr.get_files.return_value = [mock_file]
        mock_get_pr.return_value = mock_pr

        # Mock Review Result
        mock_review_code.return_value = ReviewResult(
            summary=PRSummary(
                overview="Added divide function",
                risk_score="LOW",
                rating=PRRating(overall_score=8.0),
                key_findings=[],
                positive_highlights=[],
                component_changes=[],
                action_plan=[]
            ),
            inline_comments=[
                InlineComment(
                    filename="calc.py",
                    line_number=2,
                    category="bug",
                    severity="warning",
                    title="Missing ZeroDivision check",
                    description="Divide by zero is not handled.",
                    solution="Add check for b == 0.",
                    suggested_code="if b == 0:\n    raise ValueError('Cannot divide by zero')"
                )
            ]
        )

        mock_get_contents.return_value = "def divide(a, b):\n    return a / b\n"
        mock_generate_fix.return_value = "def divide(a, b):\n    if b == 0:\n        raise ValueError('Cannot divide by zero')\n    return a / b\n"

        mock_companion = MagicMock()
        mock_companion.number = 43
        mock_companion.html_url = "https://github.com/owner/repo/pull/43"
        mock_create_pr.return_value = mock_companion

        result = autofix_pull_request(owner="owner", repo="repo", pr_number=42)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["pr_number"], 42)
        self.assertEqual(result["fix_branch"], "ai-fixes/pr-42")
        self.assertEqual(result["companion_pr_number"], 43)
        self.assertIn("calc.py", result["fixed_files"])

        mock_create_branch.assert_called_once_with("owner", "repo", "ai-fixes/pr-42", "abcdef123456", token=None)
        mock_commit_change.assert_called_once()
        mock_create_pr.assert_called_once()
        mock_post_comment.assert_called_once()


if __name__ == "__main__":
    unittest.main()
