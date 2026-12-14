import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestOnboardingAPI(unittest.TestCase):

    def test_get_bot_status(self):
        response = client.get("/api/github/status")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("connected", data)
        self.assertIn("installed_repos", data)
        self.assertIn("webhook_url", data)

    @patch("app.main.get_authenticated_user")
    def test_connect_github_success(self, mock_get_user):
        mock_get_user.return_value = {
            "login": "octocat",
            "name": "Mona Lisa Octocat",
            "avatar_url": "https://github.com/images/error/octocat_happy.gif",
            "html_url": "https://github.com/octocat",
            "public_repos": 10,
            "type": "User"
        }

        response = client.post("/api/github/connect", json={"token": "ghp_valid_test_token"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertTrue(data["connected"])
        self.assertEqual(data["user"]["login"], "octocat")

    def test_connect_github_missing_token(self):
        response = client.post("/api/github/connect", json={"token": ""})
        # Should return error if no token is configured
        self.assertIn(response.status_code, [400, 401])

    @patch("app.main.list_user_repositories")
    @patch("app.main._get_active_token")
    def test_get_user_repos(self, mock_token, mock_list_repos):
        mock_token.return_value = "ghp_valid_test_token"
        mock_list_repos.return_value = [
            {
                "id": 1,
                "name": "my-repo",
                "full_name": "octocat/my-repo",
                "owner": "octocat",
                "private": False,
                "html_url": "https://github.com/octocat/my-repo",
                "description": "Sample repo",
                "stars": 42,
                "language": "Python",
                "default_branch": "main"
            }
        ]

        response = client.get("/api/github/user-repos")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(len(data["repositories"]), 1)
        self.assertEqual(data["repositories"][0]["full_name"], "octocat/my-repo")

    def test_install_bot_repositories(self):
        payload = {"repositories": ["octocat/my-repo", "octocat/another-repo"]}
        response = client.post("/api/github/install", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertTrue(data["installed"])
        self.assertIn("octocat/my-repo", data["installed_repositories"])


if __name__ == "__main__":
    unittest.main()
