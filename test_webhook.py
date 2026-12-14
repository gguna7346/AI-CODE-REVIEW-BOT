import unittest
from fastapi.testclient import TestClient
from app.main import app


class TestWebhookEndpoint(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_ping_event(self):
        response = self.client.post(
            "/webhook",
            headers={"X-GitHub-Event": "ping"},
            json={"zen": "Non-blocking is better than blocking."}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json().get("status"), "pong")

    def test_pull_request_opened_event(self):
        payload = {
            "action": "opened",
            "pull_request": {"number": 42},
            "repository": {
                "name": "test-repo",
                "owner": {"login": "test-owner"}
            }
        }
        response = self.client.post(
            "/webhook",
            headers={"X-GitHub-Event": "pull_request"},
            json=payload
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("status"), "queued")
        self.assertEqual(data.get("pr_number"), 42)
        self.assertEqual(data.get("repository"), "test-owner/test-repo")

    def test_ignored_action_event(self):
        payload = {
            "action": "labeled",
            "pull_request": {"number": 42},
            "repository": {
                "name": "test-repo",
                "owner": {"login": "test-owner"}
            }
        }
        response = self.client.post(
            "/webhook",
            headers={"X-GitHub-Event": "pull_request"},
            json=payload
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json().get("status"), "ignored")


if __name__ == "__main__":
    unittest.main()
