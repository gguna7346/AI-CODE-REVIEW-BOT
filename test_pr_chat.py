import unittest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.pr_chat import should_respond_to_comment, handle_pr_review_comment


class TestPRChat(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_should_respond_to_comment(self):
        # Bot's own comment should be ignored
        self.assertFalse(should_respond_to_comment("hello", "ai-bot", "ai-bot"))

        # Direct mention
        self.assertTrue(should_respond_to_comment("@ai-review can we optimize this?", "developer1", "ai-bot"))
        self.assertTrue(should_respond_to_comment("@ai what if b == 0?", "developer1", "ai-bot"))

        # In-reply-to thread reply
        self.assertTrue(should_respond_to_comment("Sounds good, but what about sets?", "developer1", "ai-bot", in_reply_to_id=12345))

        # Unrelated comment with no mention and no reply
        self.assertFalse(should_respond_to_comment("LGTM! Merging soon.", "developer1", "ai-bot", in_reply_to_id=None))

    @patch("app.main.generate_chat_reply")
    def test_api_chat_endpoint(self, mock_reply):
        mock_reply.return_value = "Using a `set` gives O(1) lookup time, which is much faster than O(N) in a list."

        response = self.client.post(
            "/api/chat",
            json={
                "owner": "test-owner",
                "repo": "test-repo",
                "pr_number": 42,
                "message": "Can we optimize this using a set instead of a list?",
                "filename": "utils/search.py"
            }
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("O(1)", data["reply"])
        self.assertEqual(data["pr_number"], 42)

    def test_webhook_pull_request_review_comment_event(self):
        payload = {
            "action": "created",
            "comment": {
                "id": 999,
                "in_reply_to_id": 888,
                "body": "Can we optimize this using a set instead of a list?",
                "path": "app/service.py",
                "diff_hunk": "@@ -10,5 +10,5 @@",
                "user": {"login": "dev-user"}
            },
            "pull_request": {"number": 15},
            "repository": {
                "name": "my-project",
                "owner": {"login": "my-org"}
            }
        }

        response = self.client.post(
            "/webhook",
            headers={"X-GitHub-Event": "pull_request_review_comment"},
            json=payload
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("status"), "queued")
        self.assertEqual(data.get("action"), "pr_chat")
        self.assertEqual(data.get("comment_id"), 999)
        self.assertEqual(data.get("pr_number"), 15)

    @patch("app.pr_chat.get_authenticated_user")
    @patch("app.pr_chat.get_review_comment_thread")
    @patch("app.pr_chat.generate_chat_reply")
    @patch("app.pr_chat.reply_to_review_comment")
    def test_handle_pr_review_comment_orchestration(
        self,
        mock_reply_comment,
        mock_chat_reply,
        mock_get_thread,
        mock_auth_user
    ):
        mock_auth_user.return_value = {"login": "ai-code-bot"}
        mock_get_thread.return_value = [
            {"id": 101, "user": "ai-code-bot", "body": "Consider using a set for faster lookup."},
            {"id": 102, "user": "developer1", "body": "What if elements are not hashable?"}
        ]
        mock_chat_reply.return_value = "If elements are not hashable, you can convert them or use a dict key extractor."

        mock_reply_obj = MagicMock()
        mock_reply_obj.id = 103
        mock_reply_comment.return_value = mock_reply_obj

        comment_data = {
            "id": 102,
            "in_reply_to_id": 101,
            "body": "What if elements are not hashable?",
            "path": "main.py",
            "diff_hunk": "@@ -1,5 +1,5 @@",
            "user": {"login": "developer1"}
        }

        result = handle_pr_review_comment(
            owner="owner",
            repo="repo",
            pr_number=5,
            comment_data=comment_data,
            token="test-token"
        )

        self.assertEqual(result["status"], "replied")
        self.assertEqual(result["comment_id"], 102)
        self.assertEqual(result["reply_id"], 103)
        self.assertIn("hashable", result["reply"])

        mock_reply_comment.assert_called_once()
        args, kwargs = mock_reply_comment.call_args
        self.assertEqual(kwargs["comment_id"], 102)
        self.assertIn("🤖 AI Code Review Bot (Interactive PR Chat)", kwargs["body"])


if __name__ == "__main__":
    unittest.main()
